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
  loa request   -> /loa request                (Staff, module "LOA")  asks for your own LOA
  loa manage    -> /loa manage: cancel request (Staff, module "LOA")
  promotions    -> /promotions                 (Staff, module "promotions")
  suspensions   -> /suspension active          (Admin, module "suspensions")

  infraction issue -> /infraction issue      (Admin, module "infractions")
  infraction void  -> /infraction view: Void  (Admin, module "infractions")
  promote          -> /promote                 (Admin, module "promotions")

What changes anything goes through the same code and events as Discord: your own LOA request and cancelling it
(core.staff.loa, "leave_request" / "leave_request_cancel"), and issuing or voiding an infraction
(core.staff.infractions, "infraction" / "infraction_approval" / "infraction_void" / "infraction_log"), and
promoting someone (core.staff.promotions, "promotion").
Admin actions also need: a preview first, the rank rule (core.staff.hierarchy.CanActOn), a recent login
(checked by the API) and a pace limit. Each one is written to web_audit.
"""

import time
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from core.staff import infractions as INF
from core.staff import loa as LOA_
from core.staff import promotions as PROMO
from core.staff.hierarchy import CanActOn
from core.web import profile as P

VIEWS = {
    "quota": ("staff leaderboard", "Staff", "Quota"),
    "infractions": ("infraction list", "Admin", "infractions"),
    "loa_active": ("loa active", "Staff", "LOA"),
    "loa_pending": ("loa pending", "Staff", "LOA"),
    "loa_history": ("loa history", "Staff", "LOA"),
    "loa_request": ("loa request", "Staff", "LOA"),
    "loa_manage": ("loa manage", "Staff", "LOA"),
    "promotions": ("promotions", "Staff", "promotions"),
    "suspensions": ("suspension active", "Admin", "suspensions"),
    "infraction_issue": ("infraction issue", "Admin", "infractions"),
    "infraction_void": ("infraction view", "Admin", "infractions"),
    "promote": ("promote", "Admin", "promotions"),
}
# Same as /infraction list: infractions still waiting for approval don't count yet.
COUNTED = {"$or": [{"ApprovalStatus": {"$exists": False}}, {"ApprovalStatus": False}]}
LIMIT = 200
REASON_MAX = 500
REQUEST_GAP = 30  # seconds between two LOA requests from the same person
ACTION_GAP = 5  # seconds between two admin actions from the same person
ACTION_WINDOW, ACTION_MAX = 600, 10  # at most 10 admin actions every 10 minutes
NOTES_MAX = 1024
AUDIT = "web_audit"
EXPIRATIONS = ("", "1d", "3d", "7d", "14d", "30d", "60d", "90d")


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
    def __init__(self, db, guild, member, config, dispatch=None):
        """guild() -> the server; member(id) -> its member or None; config() -> the bot's /config;
        dispatch(event, *args) -> the bot's client.dispatch, so its listeners do the rest like in Discord."""
        self.db = db
        self.guild = guild
        self.member = member
        self.config = config
        self.dispatch = dispatch or (lambda *a: None)
        self.recent: dict[int, float] = {}
        self.actions: dict[int, list[float]] = {}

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
        Mine = await LOA_.Open(self.db, Guild.id, viewer.id)
        Out = {"active": None, "pending": None, "history": None,
               "mine": {**self.LOA(Guild, Mine), "pending": bool(Mine.get("request"))} if Mine else None,
               "can_request": Can_["loa_request"], "can_cancel": Can_["loa_manage"]}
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

    async def Plan(self, viewer, body: dict):
        """Checks a request like /loa request does. Returns (guild, start, end, reason, scheduled)."""
        Guild, Config, Can_ = await self.Context(viewer)
        if not Can_["loa_request"]:
            raise StaffError(403, "No tienes permiso para pedir ausencias (el mismo que /loa request).")
        if await LOA_.Open(self.db, Guild.id, viewer.id):
            raise StaffError(409, "Ya tienes una ausencia activa o una petición pendiente. Termínala o cancélala antes de pedir otra.")
        Reason = str(body.get("reason") or "").strip()
        if not Reason:
            raise StaffError(400, "Escribe el motivo.")
        if len(Reason) > REASON_MAX:
            raise StaffError(400, f"El motivo es demasiado largo (máximo {REASON_MAX} caracteres).")
        try:
            Days = int(body.get("days"))
        except (TypeError, ValueError):
            raise StaffError(400, "Indica cuántos días.")
        Now = datetime.now()
        Start, Scheduled = Now, False
        if body.get("start"):
            try:
                Day = date.fromisoformat(str(body["start"]))
            except ValueError:
                raise StaffError(400, "La fecha de inicio no es válida.")
            if Day < Now.date():
                raise StaffError(400, "La ausencia no puede empezar en el pasado.")
            if Day > Now.date():
                Start, Scheduled = datetime.combine(Day, datetime.min.time()), True
        if not 1 <= Days <= 1000:
            raise StaffError(400, "La ausencia tiene que durar entre 1 y 1000 días.")
        End = Start + timedelta(days=Days)
        Problem = LOA_.Problem(End, Now)
        if Problem:
            raise StaffError(400, {"past": "La ausencia no puede estar en el pasado.", "too_long": "La ausencia es demasiado larga.",
                                   "too_short": "La ausencia tiene que durar al menos un día."}[Problem])
        Channel = ((Config or {}).get("LOA") or {}).get("channel")
        if not Channel or (hasattr(Guild, "get_channel") and not Guild.get_channel(int(Channel))):
            raise StaffError(400, "No hay canal de ausencias configurado en el bot. Avisa a la administración.")
        return Guild, Start, End, Reason, Scheduled

    async def LOAPreview(self, viewer, body: dict) -> dict:
        from core.loaquota import RequestWarnings

        Guild, Start, End, Reason, _ = await self.Plan(viewer, body)
        Warnings = await RequestWarnings(SimpleNamespace(db=self.db), Guild.id, viewer.id, Start, End)
        return {"start": Iso(Start), "end": Iso(End), "days": (End - Start).days, "reason": Reason,
                "warnings": [W.replace("**", "") for W in Warnings]}

    async def LOARequest(self, viewer, body: dict) -> dict:
        from core.loaquota import RequestWarnings

        if body.get("confirm") is not True:
            raise StaffError(400, "Confirma la petición.")
        Last = self.recent.get(viewer.id, 0)
        if time.monotonic() - Last < REQUEST_GAP:
            raise StaffError(429, "Espera unos segundos antes de volver a intentarlo.")
        Guild, Start, End, Reason, Scheduled = await self.Plan(viewer, body)
        self.recent[viewer.id] = time.monotonic()
        Warnings = await RequestWarnings(SimpleNamespace(db=self.db), Guild.id, viewer.id, Start, End)
        Doc = LOA_.Document(viewer, Guild.id, Start, End, Reason, Scheduled, Warnings, source="web")
        R = await self.db["loa"].insert_one(Doc)
        self.dispatch("leave_request", R.inserted_id)
        return {"id": Doc["LoaID"], "start": Iso(Start), "end": Iso(End), "warnings": [W.replace("**", "") for W in Warnings]}

    async def LOACancel(self, viewer) -> dict:
        Guild, Config, Can_ = await self.Context(viewer)
        if not Can_["loa_manage"]:
            raise StaffError(403, "No tienes permiso para gestionar tus ausencias (el mismo que /loa manage).")
        Doc = await LOA_.Pending(self.db, Guild.id, viewer.id)
        if not Doc:
            raise StaffError(404, "No tienes ninguna petición pendiente.")
        self.dispatch("leave_request_cancel", Doc["_id"])  # the bot deletes it and its message, like in Discord
        return {"ok": True, "id": Doc.get("LoaID")}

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

    # ---------- admin actions (phase 3) ----------

    def Pace(self, viewer):
        """A few seconds between actions and a cap every 10 minutes, so a stolen session can't do much at once."""
        Now = time.monotonic()
        Done = [T for T in self.actions.get(viewer.id, []) if Now - T < ACTION_WINDOW]
        if Done and Now - Done[-1] < ACTION_GAP:
            raise StaffError(429, "Espera unos segundos antes de la siguiente acción.")
        if len(Done) >= ACTION_MAX:
            raise StaffError(429, "Has hecho muchas acciones seguidas. Espera unos minutos.")
        self.actions[viewer.id] = Done + [Now]

    async def Audit(self, viewer, guild, action: str, target: int | None, detail: dict):
        await self.db[AUDIT].insert_one({
            "guild_id": guild.id, "user": viewer.id, "action": action, "target": target,
            "detail": detail, "source": "web", "at": datetime.now(timezone.utc),
        })

    async def Target(self, guild, viewer, user_id) -> object:
        """The member to act on, with the same refusals as Discord: bots, and the rank rule."""
        if not str(user_id or "").isdigit() or len(str(user_id)) > 20:
            raise StaffError(400, "Elige a quién.")
        M = await self.member(int(user_id))
        if not M:
            raise StaffError(404, "Esa persona no está en el servidor.")
        if getattr(M, "bot", False):
            raise StaffError(400, "No se puede sancionar a un bot.")
        Refused = CanActOn(viewer, M)
        if Refused:
            raise StaffError(403, Refused.replace("**", ""))
        return M

    async def Types(self, guild_id: int, config: dict) -> list[dict]:
        """The same list /infraction issue suggests: the configured types, or the default ones."""
        from core.format import DefaultTypes

        Names = list(((config or {}).get("Infraction") or {}).get("types") or DefaultTypes())
        Docs = {D["name"]: D for D in await self.db["infractiontypeactions"].find({"guild_id": guild_id}).to_list(length=LIMIT) if D.get("name")}
        return [{"name": N, "doc": Docs.get(N)} for N in Names if isinstance(N, str)]

    async def IssueOptions(self, viewer) -> dict:
        """What the form offers: the types you may use and the people you may sanction."""
        from core.staff.profiles import Rank

        Guild, Config, Can_ = await self.Context(viewer)
        self.Need(Can_, "infraction_issue")
        Types = [{"name": T["name"], "demote": bool((T["doc"] or {}).get("DemoteRole")),
                  "escalates": bool((T["doc"] or {}).get("Escalation"))}
                 for T in await self.Types(Guild.id, Config) if INF.TypeAllowed(viewer, T["doc"])]
        Mail = await self.Mail(Guild.id)
        Ranks = {R for R in Mail.get("profile_roles") or [] if Guild.get_role(R)}
        People = []
        for M in self.Members(Guild):
            if M.id == viewer.id or not ((Rank(M, Ranks) if Ranks else None) or IsStaff(Config, M)):
                continue
            if CanActOn(viewer, M):
                continue
            People.append(self.Person(Guild, M.id, Ranks or None))
        People.sort(key=lambda X: X["name"].lower())
        return {"types": Types, "people": People, "expirations": [E for E in EXPIRATIONS if E],
                "approval": INF.NeedsApproval(Config),
                "can_skip_escalation": bool((Config.get("Module Options") or {}).get("Infraction Confirmation"))}

    async def IssuePlan(self, viewer, body: dict):
        """The checks of /infraction issue, in the same order. Returns everything Issue needs."""
        from core.format import TimeReformat

        Guild, Config, Can_ = await self.Context(viewer)
        self.Need(Can_, "infraction_issue")
        Target = await self.Target(Guild, viewer, body.get("staff"))
        Action = str(body.get("action") or "").strip()
        Types = {T["name"]: T["doc"] for T in await self.Types(Guild.id, Config)}
        if not Action or Action not in Types:
            raise StaffError(400, "Elige un tipo de sanción de la lista.")
        if not INF.TypeAllowed(viewer, Types[Action]):
            raise StaffError(403, "No tienes permiso para usar ese tipo de sanción (el mismo que en Discord).")
        if (Types[Action] or {}).get("DemoteRole"):
            raise StaffError(400, "Ese tipo de sanción baja de rango: ponla desde Discord con /infraction issue, que te deja elegir el rango.")
        Reason = str(body.get("reason") or "").strip()
        if not Reason:
            raise StaffError(400, "Escribe el motivo.")
        if len(Reason) > REASON_MAX:
            raise StaffError(400, f"El motivo es demasiado largo (máximo {REASON_MAX} caracteres).")
        Notes = str(body.get("notes") or "").strip()
        if len(Notes) > NOTES_MAX:
            raise StaffError(400, f"Las notas son demasiado largas (máximo {NOTES_MAX} caracteres).")
        Expiration = str(body.get("expiration") or "")
        if Expiration not in EXPIRATIONS:
            raise StaffError(400, "Duración no válida.")
        Channel = ((Config or {}).get("Infraction") or {}).get("channel")
        if not Channel or (hasattr(Guild, "get_channel") and not Guild.get_channel(int(Channel))):
            raise StaffError(400, "No hay canal de sanciones configurado en el bot. Avisa a la administración.")
        Plan = await INF.Escalate(self.db, Guild.id, Target.id, Action)
        return {"guild": Guild, "config": Config, "target": Target, "plan": Plan, "reason": Reason, "notes": Notes,
                "expiration": await TimeReformat(Expiration) if Expiration else None, "anonymous": body.get("anonymous") is True,
                "approval": INF.NeedsApproval(Config),
                "can_skip": bool((Config.get("Module Options") or {}).get("Infraction Confirmation"))}

    def Summary(self, P_: dict) -> dict:
        Plan = P_["plan"]
        return {
            "staff": self.Person(P_["guild"], P_["target"].id),
            "action": Plan["action"],
            "asked": Plan["original"] if Plan["escalated"] else None,
            "chain": Plan["chain"] if Plan["escalated"] else [],
            "reason": P_["reason"],
            "notes": P_["notes"] or None,
            "expires": Iso(P_["expiration"]),
            "anonymous": P_["anonymous"],
            "approval": P_["approval"],
            "can_skip_escalation": P_["can_skip"] and Plan["escalated"],
        }

    async def IssuePreview(self, viewer, body: dict) -> dict:
        return self.Summary(await self.IssuePlan(viewer, body))

    async def Issue(self, viewer, body: dict) -> dict:
        if body.get("confirm") is not True:
            raise StaffError(400, "Revisa la vista previa y confirma.")
        P_ = await self.IssuePlan(viewer, body)
        Skip = body.get("skip_escalation") is True
        if Skip and not (P_["can_skip"] and P_["plan"]["escalated"]):
            raise StaffError(400, "Aquí no se puede ignorar el escalado.")
        self.Pace(viewer)
        Doc = INF.Document(P_["guild"].id, P_["target"].id, viewer.id, P_["plan"], P_["reason"], P_["notes"],
                           P_["expiration"], "True" if P_["anonymous"] else None, P_["approval"], source="web")
        if Skip:
            INF.SkipEscalation(Doc, P_["plan"])
        Id = await INF.Commit(self.db, self.dispatch, P_["config"], Doc, P_["plan"])
        await self.Audit(viewer, P_["guild"], "infraction_issue", P_["target"].id,
                         {"infraction": Doc["random_string"], "type": Doc["action"], "_id": str(Id), "approval": P_["approval"]})
        return {**self.Summary(P_), "id": Doc["random_string"], "action": Doc["action"]}

    async def Void(self, viewer, body: dict) -> dict:
        """The Void button of /infraction view. Never deletes for good from the web."""
        Guild, Config, Can_ = await self.Context(viewer)
        self.Need(Can_, "infraction_void")
        if body.get("confirm") is not True:
            raise StaffError(400, "Confirma que quieres anularla.")
        Id = str(body.get("id") or "")
        if not Id.isalnum() or len(Id) > 20:
            raise StaffError(400, "Sanción no válida.")
        Doc = await self.db["infractions"].find_one({"guild_id": Guild.id, "random_string": Id})
        if not Doc:
            raise StaffError(404, "No encuentro esa sanción.")
        if Doc.get("voided"):
            raise StaffError(409, "Esa sanción ya está anulada.")
        await self.Target(Guild, viewer, Doc.get("staff"))  # you can't void your own, or one of someone above you
        self.Pace(viewer)
        await self.db["infractions"].update_one({"_id": Doc["_id"]}, {"$set": {"voided": True}, "$unset": {"expiration": ""}})
        self.dispatch("infraction_void", Doc["_id"])
        self.dispatch("infraction_log", Doc["_id"], "delete", viewer)
        await self.Audit(viewer, Guild, "infraction_void", Doc.get("staff"), {"infraction": Id, "type": Doc.get("action")})
        return {"ok": True, "id": Id}

    # ---------- promoting ----------

    def RankChoice(self, role, viewer) -> dict:
        return {**RankInfo(role), "allowed": viewer.top_role.position > role.position}

    async def OGRanks(self, guild) -> list:
        """Servers without a ladder: /promote lets you pick any role; the web offers the profile ranks."""
        Mail = await self.Mail(guild.id)
        return sorted((R for R in (guild.get_role(I) for I in Mail.get("profile_roles") or []) if R), key=lambda R: R.position)

    async def PromoteOptions(self, viewer) -> dict:
        from core.staff.profiles import Rank

        Guild, Config, Can_ = await self.Context(viewer)
        self.Need(Can_, "promote")
        System = PROMO.System(Config)
        Ladders = []
        if System == "single":
            Ladders = [{"name": None, "ranks": [self.RankChoice(R, viewer) for R in PROMO.Ladder(Config, Guild) or []]}]
        elif System == "multi":
            Ladders = [{"name": D["name"], "ranks": [self.RankChoice(R, viewer) for R in PROMO.Ladder(Config, Guild, D["name"]) or []]}
                       for D in PROMO.Departments(Config)]
        else:
            Ladders = [{"name": None, "ranks": [self.RankChoice(R, viewer) for R in await self.OGRanks(Guild)]}]
        Mail = await self.Mail(Guild.id)
        Ranks = {R for R in Mail.get("profile_roles") or [] if Guild.get_role(R)}
        People = [self.Person(Guild, M.id, Ranks or None) for M in self.Members(Guild)
                  if M.id != viewer.id and ((Rank(M, Ranks) if Ranks else None) or IsStaff(Config, M))]
        People.sort(key=lambda X: X["name"].lower())
        return {"system": System, "ladders": Ladders, "people": People}

    async def PromotePlan(self, viewer, body: dict) -> dict:
        Guild, Config, Can_ = await self.Context(viewer)
        self.Need(Can_, "promote")
        if not (Config or {}).get("Promo"):
            raise StaffError(400, "Los ascensos no están configurados en el bot.")
        Who = str(body.get("staff") or "")
        if not Who.isdigit() or len(Who) > 20:
            raise StaffError(400, "Elige a quién.")
        if int(Who) == viewer.id:
            raise StaffError(403, "No puedes ascenderte a ti mismo.")
        Member = await self.member(int(Who))
        if not Member:
            raise StaffError(404, "Esa persona no está en el servidor.")
        if getattr(Member, "bot", False):
            raise StaffError(400, "No se puede ascender a un bot.")
        Reason = str(body.get("reason") or "").strip()
        if not Reason:
            raise StaffError(400, "Escribe el motivo.")
        if len(Reason) > REASON_MAX:
            raise StaffError(400, f"El motivo es demasiado largo (máximo {REASON_MAX} caracteres).")
        Channel = (Config.get("Promo") or {}).get("channel")
        if not Channel or (hasattr(Guild, "get_channel") and not Guild.get_channel(int(Channel))):
            raise StaffError(400, "No hay canal de ascensos configurado en el bot. Avisa a la administración.")
        Until = await PROMO.OnCooldown(self.db, Guild.id, Member.id, (Config.get("Promo") or {}).get("Cooldown"))
        if Until:
            raise StaffError(409, f"{Member.display_name} ascendió hace poco. Podrás volver a ascenderle el {Until.strftime('%d/%m/%Y')}.")
        System = PROMO.System(Config)
        RankId = str(body.get("rank") or "")
        Skip = Guild.get_role(int(RankId)) if RankId.isdigit() else None
        if RankId and not Skip:
            raise StaffError(400, "Ese rango no existe.")
        Department = str(body.get("department") or "") or None
        if System == "og":
            Allowed_ = await self.OGRanks(Guild)
            if not Skip or Skip not in Allowed_:
                raise StaffError(400, "Elige el rango nuevo.")
            if viewer.top_role.position <= Skip.position:
                raise StaffError(403, f"No puedes ascender a nadie a {Skip.name}: está a tu nivel o por encima.")
            Previous, New = None, Skip
        else:
            Ladder = PROMO.Ladder(Config, Guild, Department)
            if Ladder is None:
                raise StaffError(400, "Elige el departamento.")
            if not Ladder:
                raise StaffError(400, "La escalera de rangos no está configurada en el bot.")
            if Skip is not None and Skip not in Ladder:
                raise StaffError(400, "Ese rango no es de esta escalera.")
            Previous, New, Problem = PROMO.Next(Ladder, viewer, Member, Skip)
            if Problem in ("skip_not_allowed", "not_allowed"):
                raise StaffError(403, f"No puedes ascender a nadie a {New.name}: está a tu nivel o por encima.")
            if Problem == "top":
                raise StaffError(409, f"{Member.display_name} ya está en lo más alto de la escalera.")
        return {"guild": Guild, "config": Config, "member": Member, "previous": Previous, "new": New, "reason": Reason,
                "system": System, "department": Department, "skip": RankId or None}

    def PromoSummary(self, P_: dict) -> dict:
        return {"staff": self.Person(P_["guild"], P_["member"].id), "previous": RankInfo(P_["previous"]),
                "new": RankInfo(P_["new"]), "reason": P_["reason"], "department": P_["department"]}

    async def PromotePreview(self, viewer, body: dict) -> dict:
        return self.PromoSummary(await self.PromotePlan(viewer, body))

    async def Promote(self, viewer, body: dict) -> dict:
        if body.get("confirm") is not True:
            raise StaffError(400, "Revisa la vista previa y confirma.")
        P_ = await self.PromotePlan(viewer, body)
        self.Pace(viewer)
        Doc = PROMO.Document(P_["guild"].id, viewer.id, P_["member"].id, P_["reason"], P_["new"], P_["previous"],
                             P_["system"], P_["department"], P_["skip"], source="web")
        R = await self.db["promotions"].insert_one(Doc)
        self.dispatch("promotion", R.inserted_id, P_["config"])
        await self.Audit(viewer, P_["guild"], "promote", P_["member"].id,
                         {"promotion": Doc["random_string"], "new": Doc["new"], "previous": Doc["previous"]})
        return {**self.PromoSummary(P_), "id": Doc["random_string"]}


# ---------- expedientes (tasks drawn as classified documents; see core/dossier.py) ----------


async def _dossier_level(member) -> int:
    from cogs.Modules.credentials import Settings as CardSettings
    from core import credentials as CR

    L = CR.Level({R.id for R in getattr(member, "roles", [])}, member.id, await CardSettings(member.guild.id))
    return 99 if L == "omni" else (L or 0)


def _dossier_fields(body: dict) -> dict:
    from core.dossier import FORMATS

    Fmt = str(body.get("format") or "clasificado")
    if Fmt not in FORMATS:
        raise StaffError(400, "Formato desconocido.")
    Title, Text = str(body.get("title") or "").strip()[:100], str(body.get("text") or "").strip()[:1500]
    if not Title or not Text:
        raise StaffError(400, "Faltan el título o la descripción.")
    try:
        Level = int(body.get("level") or 2)
    except (TypeError, ValueError):
        Level = 2
    Priority = body.get("priority") if body.get("priority") in ("high", "medium", "low") else "medium"
    return {"format": Fmt, "title": Title, "text": Text, "level": max(1, min(5, Level)), "priority": Priority,
            "procedure": str(body.get("procedure") or "").strip()[:600], "note": str(body.get("note") or "").strip()[:300],
            "department": body.get("department") or None, "assignees": [int(A) for A in (body.get("assignees") or []) if str(A).isdigit()][:10],
            "deadline": str(body.get("deadline") or "").strip()}


async def DossierList(self, viewer) -> dict:
    """Every expediente, newest first, and whether the viewer's card is enough to read each one whole."""
    from core.dossier import FORMATS, Plain

    Guild, Config, _ = await self.Context(viewer)
    Mine = await _dossier_level(viewer)
    Docs = await self.db["mail_tasks"].find({"guild_id": Guild.id, "dossier": {"$ne": None}}).sort("number", -1).to_list(length=LIMIT)
    Departments = []
    if Mine >= 3:  # where a new one can be posted (none: Cosas por debatir)
        from core.mail.config import Mail

        Departments = [{"id": D["id"], "name": D["name"]} for D in (await Mail().Get(Guild.id))["departments"]]
    return {"level": Mine, "can_create": Mine >= 3, "formats": {K: {"emoji": E, "name": N} for K, (E, N) in FORMATS.items()},
            "departments": Departments,
            "items": [{"number": D["number"], "id": f"SOT-{D['number']:04d}", "title": Plain(D["title"]), "format": D["dossier"].get("format"),
                       "level": D["dossier"].get("level", 1), "status": D.get("status"), "priority": D.get("priority"),
                       "readable": Mine >= int(D["dossier"].get("level", 1)), "created_at": Iso(D.get("created_at"))} for D in Docs]}


async def DossierImage(self, viewer, number: int):
    """The expediente as PNG: whole if the viewer's card reaches its level, censored otherwise."""
    from fastapi.responses import Response

    from cogs.Modules.Mail.tasks import DossierFile
    from core.mail.config import Mail

    Guild, _, _ = await self.Context(viewer)
    Task = await self.db["mail_tasks"].find_one({"guild_id": Guild.id, "number": int(number), "dossier": {"$ne": None}})
    if not Task:
        raise StaffError(404, "Ese expediente no existe.")
    Whole = await _dossier_level(viewer) >= int(Task["dossier"].get("level", 1))
    File = await DossierFile(Guild, Task, await Mail().Get(Guild.id), censored=not Whole)
    return Response(File.fp.read(), media_type="image/png", headers={"Cache-Control": "private, max-age=30"})


async def DossierPreview(self, viewer, body: dict):
    """What the expediente would look like (whole, or censored with ?censored), before creating it."""
    import asyncio

    from fastapi.responses import Response

    from core.dossier import CLASSES, Draw

    Guild, _, _ = await self.Context(viewer)
    if await _dossier_level(viewer) < 3:
        raise StaffError(403, "Los expedientes los crea el staff de nivel 3 o más.")
    F = _dossier_fields(body)
    Who = ", ".join((Guild.get_member(A).display_name if Guild.get_member(A) else str(A)) for A in F["assignees"])
    T = {"id": "SOT-????", "number": 0, "title": F["title"], "text": F["text"], "class": CLASSES[F["priority"]], "level": F["level"],
         "dept": body.get("department_name") or "Mando Central", "who": Who, "deadline": F["deadline"], "by": viewer.display_name,
         "procedure": F["procedure"], "note": F["note"], "log": [], "format": F["format"], "status": "open"}
    Icon = None
    if Guild.icon:
        try:
            Icon = await Guild.icon.with_size(256).with_static_format("png").read()
        except Exception:
            pass
    Data = await asyncio.to_thread(Draw, T, bool(body.get("censored")), Icon, 0.6)
    return Response(Data, media_type="image/png")


async def DossierCreate(self, viewer, body: dict) -> dict:
    """Creates the expediente like /tareas expediente: posted in the department's channel (or Cosas por debatir)."""
    from cogs.Modules.Mail.tasks import CreateTask
    from core.mail.config import Department, Mail
    from core.mail.tasks import ParseDeadline

    Guild, _, _ = await self.Context(viewer)
    if await _dossier_level(viewer) < 3:
        raise StaffError(403, "Los expedientes los crea el staff de nivel 3 o más.")
    F = _dossier_fields(body)
    Config = await Mail().Get(Guild.id)
    Dep = F["department"] if F["department"] and Department(Config, F["department"]) else None
    Deadline = None
    if F["deadline"]:
        try:
            from core.economy.config import EcoConfig

            Offset = (await EcoConfig().Get(Guild.id))["activity"].get("utc_offset", 0)
        except Exception:
            Offset = 0
        try:
            Deadline = ParseDeadline(F["deadline"], datetime.now(timezone.utc), Offset)
        except ValueError:
            raise StaffError(400, "No entiendo la fecha límite. Usa 3d, 12h o 05/12 18:00.")
    Task = await CreateTask(Guild, None, {
        "by": viewer.id, "title": F["title"], "text": F["text"], "priority": F["priority"], "owner": "dept", "department": Dep,
        "assignees": [A for A in F["assignees"] if Guild.get_member(A)], "deadline": Deadline,
        "dossier": {"format": F["format"], "level": F["level"], "procedure": F["procedure"], "note": F["note"], "log": []},
    }, Config)
    return {"number": Task["number"], "id": f"SOT-{Task['number']:04d}", "posted": bool(Task.get("posted_in")), "problem": Task.get("post_problem")}


WebStaff.Dossiers, WebStaff.DossierImage, WebStaff.DossierPreview, WebStaff.DossierCreate = DossierList, DossierImage, DossierPreview, DossierCreate
