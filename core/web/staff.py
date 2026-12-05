"""
The staff panel, read-only for now. Every view asks the same question the matching Discord command asks,
live, on every request (config, roles, Advanced Permissions and enabled modules), so the website never shows
someone more than the bot would:

  team          -> anyone the bot counts as staff (the same people who see the Staff section)
  quota         -> /staff leaderboard          (Staff, module "Quota")
  infractions   -> /infraction list            (Admin, module "infractions"); your own are always yours to see
  loa active    -> /loa active                 (Staff, module "LOA")
  loa pending   -> /loa pending                (Staff, module "LOA")
  loa history   -> /loa history (your own)     (Staff, module "LOA")
  promotions    -> /promotions                 (Staff, module "promotions")
  suspensions   -> /suspension active          (Admin, module "suspensions")

Nothing here writes to the database.
"""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from core.web import profile as P

VIEWS = {
    "quota": ("staff leaderboard", "Staff", "Quota"),
    "infractions": ("infraction list", "Admin", "infractions"),
    "loa_active": ("loa active", "Staff", "LOA"),
    "loa_pending": ("loa pending", "Staff", "LOA"),
    "loa_history": ("loa history", "Staff", "LOA"),
    "promotions": ("promotions", "Staff", "promotions"),
    "suspensions": ("suspension active", "Admin", "suspensions"),
}
# Same as /infraction list: infractions still waiting for approval don't count yet.
COUNTED = {"$or": [{"ApprovalStatus": {"$exists": False}}, {"ApprovalStatus": False}]}
LIMIT = 200  # rows per list; the panel is for one server


class StaffError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def Allowed(config: dict | None, member, command: str, level: str, module: str) -> bool:
    """core.bot.permissions.Permissions + core.bot.Module.ModuleIsEnabled, without Discord."""
    from core.bot.permissions import RequireAdmin, RequireStaff

    if not config or not (config.get("Modules") or {}).get(module):
        return False
    Advanced = config.get("Advanced Permissions") or {}
    if command in Advanced:  # when a command has its own roles, only those roles count (same as the bot)
        Roles = Advanced[command] if isinstance(Advanced[command], list) else [Advanced[command]]
        return any(R.id in Roles for R in getattr(member, "roles", []))
    Perms = config.get("Permissions") or {}
    if not Perms or not Perms.get("adminrole"):
        return False
    return RequireAdmin(config, member) if level == "Admin" else RequireStaff(config, member)


def Can(config: dict | None, member) -> dict:
    return {Name: Allowed(config, member, *Rule) for Name, Rule in VIEWS.items()}


def IsStaff(config: dict | None, member) -> bool:
    """core.bot.permissions.check_admin_and_staff: has a staff or admin role."""
    Perms = (config or {}).get("Permissions") or {}
    Ids = []
    for Key in ("staffrole", "adminrole"):
        V = Perms.get(Key) or []
        Ids += V if isinstance(V, list) else [V]
    return any(R.id in Ids for R in getattr(member, "roles", []))


def Iso(dt) -> str | None:
    if not isinstance(dt, datetime):
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).isoformat()


def Epoch(ts) -> str | None:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat() if isinstance(ts, (int, float)) else Iso(ts)


def Naive(dt: datetime) -> datetime:
    """The bot stores naive datetimes; compare like with like."""
    return dt.replace(tzinfo=None) if dt.tzinfo else dt


def Color(role) -> str | None:
    C = getattr(getattr(role, "colour", None), "value", 0)
    return f"#{C:06x}" if C else None


def RankInfo(role) -> dict | None:
    if not role:
        return None
    from core.staff.medals import CleanName

    return {"id": str(role.id), "name": CleanName(role.name), "color": Color(role), "position": getattr(role, "position", 0)}


class WebStaff:
    def __init__(self, db, guild, member, config):
        """guild() -> the server; member(id) -> its member or None; config() -> the bot's /config."""
        self.db = db
        self.guild = guild
        self.member = member
        self.config = config

    # ---------- shared ----------

    async def Mail(self, guild_id: int) -> dict:
        """The Mando Central config (profile roles, medals, departments), read without creating it."""
        from core.mail.config import CONFIG, DefaultConfig, OFFICES

        Doc = await self.db[CONFIG].find_one({"_id": guild_id}) or DefaultConfig(guild_id)
        Doc.setdefault("offices", {})
        for Office in OFFICES:
            Doc["offices"].setdefault(Office, {"role": None, "credential": None})
        Doc.setdefault("departments", [])
        return Doc

    async def Context(self, viewer):
        Config = await self.config()
        if not P.Access(viewer, Config)["staff"]:
            raise StaffError(403, "Esta sección es solo para el staff.")
        return self.guild(), Config, Can(Config, viewer)

    def Need(self, can: dict, view: str):
        if not can.get(view):
            raise StaffError(403, "No tienes permiso para ver esto (el mismo que en Discord).")

    def Person(self, guild, user_id, rank_roles: set[int] | None = None) -> dict:
        M = guild.get_member(int(user_id)) if user_id else None
        Out = {
            "id": str(user_id) if user_id else None,
            "name": M.display_name if M else "Usuario que se fue",
            "avatar": P.Avatar(M) if M else None,
        }
        if rank_roles is not None and M:
            from core.staff.profiles import Rank

            Out["rank"] = RankInfo(Rank(M, rank_roles))
        return Out

    def Members(self, guild) -> list:
        return [M for M in getattr(guild, "members", []) if not getattr(M, "bot", False)]

    async def ActiveLOAs(self, guild_id: int) -> list[dict]:
        return await self.db["loa"].find(
            {"guild_id": guild_id, "request": False, "active": True, "LoaID": {"$exists": True}}
        ).to_list(length=LIMIT)

    # ---------- overview ----------

    async def Overview(self, viewer) -> dict:
        from core.staff.profiles import Rank

        Guild, Config, Can_ = await self.Context(viewer)
        Mail = await self.Mail(Guild.id)
        Ranks = {R for R in Mail.get("profile_roles") or [] if Guild.get_role(R)}
        OnLOA = {L.get("user") for L in await self.ActiveLOAs(Guild.id)}

        # The roster: everyone with a profile role, grouped by their highest one (like /staff perfil panel).
        Groups: dict[int, dict] = {}
        Staff = 0
        for M in self.Members(Guild):
            # With profile roles chosen, they decide who is on the roster; otherwise the bot's staff/admin roles do.
            R = Rank(M, Ranks) if Ranks else None
            if (R is None) if Ranks else not IsStaff(Config, M):
                continue
            Staff += 1
            Key = R.id if R else 0
            G = Groups.setdefault(Key, {"rank": RankInfo(R) or {"id": "0", "name": "Staff", "color": None, "position": -1}, "members": []})
            G["members"].append({"id": str(M.id), "name": M.display_name, "avatar": P.Avatar(M), "loa": M.id in OnLOA})
        Team = sorted(Groups.values(), key=lambda G: -G["rank"]["position"])
        for G in Team:
            G["members"].sort(key=lambda X: X["name"].lower())

        Stats = {"staff": Staff, "loa": len(OnLOA) if Can_["loa_active"] else None, "suspended": None, "infractions": None}
        if Can_["suspensions"]:
            Stats["suspended"] = await self.db["Suspensions"].count_documents({"guild_id": Guild.id, "active": True})
        if Can_["infractions"]:
            Since = Naive(datetime.now(timezone.utc) - timedelta(days=30))
            Stats["infractions"] = await self.db["infractions"].count_documents(
                {"guild_id": Guild.id, "voided": {"$ne": True}, "timestamp": {"$gte": Since}, **COUNTED}
            )
        return {
            "viewer": {"id": str(viewer.id), "name": viewer.display_name, "admin": P.Access(viewer, Config)["admin"]},
            "can": Can_,
            "stats": Stats,
            "team": Team,
            "guild": {"name": getattr(Guild, "name", "LOJI")},
        }

    # ---------- quota ----------

    async def Quota(self, viewer) -> dict:
        from core.loaquota import EffectiveQuota, QuotaWindow

        Guild, Config, Can_ = await self.Context(viewer)
        self.Need(Can_, "quota")
        Client = SimpleNamespace(db=self.db)
        Window = await QuotaWindow(Client, Guild.id)
        Docs = await self.db["messages"].find({"guild_id": Guild.id}).sort("message_count", -1).to_list(length=750)
        Counts = {D.get("user_id"): int(D.get("message_count") or 0) for D in Docs}
        Rows = []
        for M in self.Members(Guild):
            if not IsStaff(Config, M):
                continue
            Messages = Counts.get(M.id, 0)
            Quota, _, Reduction = await EffectiveQuota(Client, M, Config, Window)
            Excused = bool(Reduction) and Quota <= 0
            Rows.append({
                **self.Person(Guild, M.id),
                "messages": Messages,
                "quota": max(0, Quota),
                "reduction": Reduction,
                "status": "loa" if Excused else ("none" if Quota <= 0 else ("met" if Messages >= Quota else "behind")),
            })
        Rows.sort(key=lambda R: (-R["messages"], R["name"].lower()))
        for I, R in enumerate(Rows):
            R["position"] = I + 1
        return {"start": Iso(Window[0]), "end": Iso(Window[1]), "rows": Rows,
                "me": next((R for R in Rows if R["id"] == str(viewer.id)), None)}

    # ---------- infractions ----------

    def Infraction(self, guild, doc: dict, full: bool) -> dict:
        Exp = doc.get("expiration")
        Hidden = doc.get("annonymous") and not full
        return {
            "id": doc.get("random_string"),
            "staff": self.Person(guild, doc.get("staff")),
            "by": None if Hidden else self.Person(guild, doc.get("management")),
            "action": doc.get("action"),
            "reason": doc.get("reason"),
            "notes": doc.get("notes") if full else None,
            "date": Iso(doc.get("timestamp")),
            "expires": Iso(Exp),
            "expired": bool(doc.get("expired")) or (isinstance(Exp, datetime) and Naive(Exp) < datetime.now()),
            "voided": bool(doc.get("voided")),
            "escalated_from": doc.get("EscalatedFrom") if full else None,
        }

    async def Infractions(self, viewer, scope: str = "active", staff: str | None = None) -> dict:
        Guild, Config, Can_ = await self.Context(viewer)
        Mine = staff == str(viewer.id)
        if not Mine:
            self.Need(Can_, "infractions")
        if scope not in ("active", "voided", "expired", "all"):
            raise StaffError(400, "scope no válido")
        Query = {"guild_id": Guild.id, **COUNTED}
        if staff:
            if not staff.isdigit():
                raise StaffError(400, "staff no válido")
            Query["staff"] = int(staff)
        if scope == "voided":
            Query["voided"] = True
        elif scope == "expired":
            Query["expired"] = True
        elif scope == "active":
            Query["voided"] = {"$ne": True}
        Docs = await self.db["infractions"].find(Query).sort("timestamp", -1).to_list(length=LIMIT)
        Full = Can_["infractions"]
        return {"scope": scope, "rows": [self.Infraction(Guild, D, Full) for D in Docs]}

    # ---------- leave of absence ----------

    def LOA(self, guild, doc: dict) -> dict:
        return {
            "id": doc.get("LoaID"),
            "staff": self.Person(guild, doc.get("user")),
            "start": Iso(doc.get("start_time")),
            "end": Iso(doc.get("end_time")),
            "reason": doc.get("reason"),
        }

    async def LOAs(self, viewer) -> dict:
        Guild, Config, Can_ = await self.Context(viewer)
        if not (Can_["loa_active"] or Can_["loa_pending"] or Can_["loa_history"]):
            self.Need(Can_, "loa_active")
        Out = {"active": None, "pending": None, "history": None}
        if Can_["loa_active"]:
            Out["active"] = [self.LOA(Guild, D) for D in await self.ActiveLOAs(Guild.id)]
        if Can_["loa_pending"]:
            Docs = await self.db["loa"].find(
                {"guild_id": Guild.id, "request": True, "active": False, "LoaID": {"$exists": True}}
            ).to_list(length=LIMIT)
            Out["pending"] = [self.LOA(Guild, D) for D in Docs]
        if Can_["loa_history"]:
            Docs = await self.db["loa"].find(
                {"guild_id": Guild.id, "user": viewer.id, "active": False, "request": False,
                 "Declined": {"$exists": False}, "LoaID": {"$exists": True}}
            ).sort("end_time", -1).to_list(length=LIMIT)
            Out["history"] = [self.LOA(Guild, D) for D in Docs]
        return Out

    # ---------- promotions ----------

    async def Promotions(self, viewer, staff: str | None = None) -> dict:
        Guild, Config, Can_ = await self.Context(viewer)
        self.Need(Can_, "promotions")
        Query = {"guild_id": Guild.id}
        if staff:
            if not staff.isdigit():
                raise StaffError(400, "staff no válido")
            Query["staff"] = int(staff)
        Docs = await self.db["promotions"].find(Query).sort("timestamp", -1).to_list(length=LIMIT)
        Rows = []
        for D in Docs:
            New, Old = Guild.get_role(D.get("new") or 0), Guild.get_role(D.get("previous") or 0)
            Rows.append({
                "id": D.get("random_string"),
                "staff": self.Person(Guild, D.get("staff")),
                "by": None if D.get("annonymous") else self.Person(Guild, D.get("management")),
                "new": RankInfo(New),
                "previous": RankInfo(Old),
                "reason": D.get("reason"),
                "date": Iso(D.get("timestamp")),
                "voided": bool(D.get("voided")),
            })
        return {"rows": Rows}

    # ---------- suspensions ----------

    async def Suspensions(self, viewer) -> dict:
        Guild, Config, Can_ = await self.Context(viewer)
        self.Need(Can_, "suspensions")
        Docs = await self.db["Suspensions"].find({"guild_id": Guild.id, "active": True}).sort("end_time", 1).to_list(length=LIMIT)
        return {"rows": [{
            "staff": self.Person(Guild, D.get("staff")),
            "by": self.Person(Guild, D.get("management")) if D.get("management") else None,
            "start": Iso(D.get("start_time")),
            "end": Iso(D.get("end_time")),
            "reason": D.get("reason"),
            "notes": D.get("notes"),
        } for D in Docs]}

    # ---------- one member ----------

    async def Profile(self, viewer, user_id: str) -> dict:
        from core.staff.medals import CleanName, MedalRoles
        from core.staff.profiles import ADMIN_GROUP, Groups, Rank

        Guild, Config, Can_ = await self.Context(viewer)
        if not user_id.isdigit() or len(user_id) > 20:
            raise StaffError(404, "No encontrado")
        M = await self.member(int(user_id))
        if not M:
            raise StaffError(404, "Esa persona no está en el servidor")
        Mail = await self.Mail(Guild.id)
        Ranks = {R for R in Mail.get("profile_roles") or [] if Guild.get_role(R)}
        R = Rank(M, Ranks) if Ranks else None
        if R is None and not IsStaff(Config, M):
            raise StaffError(404, "Esa persona no es parte del staff")
        Doc = await self.db["StaffProfiles"].find_one({"guild_id": Guild.id, "staff": M.id}) or {}
        Since = Doc.get("since") if Doc.get("rank") == getattr(R, "id", None) else None

        Feedback = await self.db["feedback"].find({"guild_id": Guild.id, "staff": M.id}).sort("date", -1).to_list(length=None)
        from core.staff.feedback import Summary

        Rating, Count = Summary(Feedback)
        Departments, Seen = [], set()
        try:
            for Group, Dep in Groups(M, Mail):
                if Dep not in Seen:
                    Seen.add(Dep)
                    Departments.append({"name": Dep, "group": None if Group in (Dep, ADMIN_GROUP) else Group})
        except (KeyError, TypeError):
            pass
        Medals = [{"name": CleanName(X.name), "color": Color(X),
                   "icon": str(X.display_icon.url) if getattr(getattr(X, "display_icon", None), "url", None) else getattr(X, "unicode_emoji", None)}
                  for X in MedalRoles(M, Mail)]
        Total = len([X for X in Mail.get("medal_roles") or [] if Guild.get_role(X)])

        Out = {
            **self.Person(Guild, M.id),
            "rank": RankInfo(R),
            "since": Iso(Since),
            "specialty": Doc.get("specialty"),
            "description": Doc.get("description"),
            "departments": Departments,
            "medals": {"have": Medals, "total": Total},
            "rating": {"average": round(Rating, 1) if Rating is not None else None, "count": Count,
                       "recent": [{"rating": X.get("rating"), "comment": X.get("feedback") or None, "date": Epoch(X.get("date"))}
                                  for X in Feedback[:5]]},
            "joined": Iso(getattr(M, "joined_at", None)),
            "me": M.id == viewer.id,
            "quota": None, "promotions": None, "infractions": None,
        }
        if Can_["quota"] or Out["me"]:
            from core.loaquota import EffectiveQuota, QuotaWindow

            Client = SimpleNamespace(db=self.db)
            Q, _, Reduction = await EffectiveQuota(Client, M, Config, await QuotaWindow(Client, Guild.id))
            Msg = await self.db["messages"].find_one({"guild_id": Guild.id, "user_id": M.id}) or {}
            Out["quota"] = {"messages": int(Msg.get("message_count") or 0), "quota": max(0, Q), "reduction": Reduction}
        if Can_["promotions"]:
            Out["promotions"] = (await self.Promotions(viewer, str(M.id)))["rows"][:20]
        if Can_["infractions"] or Out["me"]:
            Out["infractions"] = (await self.Infractions(viewer, "all", str(M.id)))["rows"][:20]
        return Out
