"""
Entretenimiento → Sorteos and Drops on the website. Same people as Discord: the growth role to see the tab, and
"Gestionar eventos" (or admin) like /sorteo to run them. Giveaways go through the same cog as /sorteo crear
(cogs/Modules/Growth/giveaways.py); drops through cogs/Modules/Growth/drops.py.

  GET  /api/fun/giveaways            -> defaults, channels, roles, the team template, running and recent giveaways
  POST /api/fun/giveaways/render     -> the message as it will look (no saving)
  POST /api/fun/giveaways/preview    -> the message by DM
  POST /api/fun/giveaways            -> publish
  POST /api/fun/giveaways/{id}/end | reroll {count} | cancel
  GET  /api/fun/drops                -> channels, roles, the team template, scheduled/live and recent drops
  POST /api/fun/drops/render | preview | (create)
  POST /api/fun/drops/{id}/close | cancel
"""

import random
from datetime import timedelta

from core import drops as D
from core import giveaways as G
from core.fun_templates import DROP, GIVEAWAY

RECENT = 20


def CanPrizes(member) -> bool:
    """/sorteo's rule: administrator, Gestionar servidor or Gestionar eventos."""
    P = getattr(member, "guild_permissions", None)
    return bool(P and (getattr(P, "administrator", False) or getattr(P, "manage_guild", False) or getattr(P, "manage_events", False)))


def Ids(values, limit: int, what: str, guild) -> list[int]:
    Out = []
    for V in values or []:
        if not str(V).isdigit():
            continue
        R = guild.get_role(int(V))
        if not R:
            from core.web.fun import FunError

            raise FunError(400, f"Un rol de «{what}» ya no existe.")
        if R.id not in Out:
            Out.append(R.id)
    if len(Out) > limit:
        from core.web.fun import FunError

        raise FunError(400, f"Como mucho {limit} roles en «{what}».")
    return Out


def VipTiers():
    from core.vip import TIERS

    return TIERS


def VipOrder():
    from core.vip import ORDER

    return ORDER


class Prizes:
    """Mixed into core.web.fun.WebFun."""

    async def NeedPrizes(self, member):
        from core.web.fun import FunError, IsGrowth

        if not IsGrowth(member):
            raise FunError(403, "Entretenimiento es solo para el equipo de Crecimiento.")
        if not CanPrizes(member):
            raise FunError(403, "Hace falta el permiso Gestionar eventos, igual que para /sorteo.")

    def Channels(self, guild) -> list[dict]:
        return [{"id": str(C.id), "name": C.name} for C in getattr(guild, "text_channels", [])]

    def Ping(self, guild, value) -> int | None:
        from core.web.fun import FunError

        if value in (None, "", 0):
            return None
        if value == "everyone":
            return guild.id  # the @everyone role has the server's id
        if not str(value).isdigit() or not guild.get_role(int(value)):
            raise FunError(400, "Ese rol para avisar ya no existe.")
        return int(value)

    def Channel(self, guild, value, what="el canal") -> int:
        from core.web.fun import FunError

        C = guild.get_channel(int(value)) if str(value or "").isdigit() else None
        if not C or C.__class__.__name__ not in ("TextChannel", "Thread"):
            raise FunError(400, f"Elige {what}.")
        return C.id

    async def Json(self, text) -> str | None:
        from core.community import ParseCardJson
        from core.web.fun import JSON_MAX, FunError

        Text = str(text or "").strip()
        if not Text:
            return None
        if len(Text) > JSON_MAX:
            raise FunError(400, "El JSON es demasiado largo.")
        try:
            ParseCardJson(Text)
        except ValueError as e:
            raise FunError(400, f"Diseño JSON: {e}")
        return Text

    def Context(self, guild, member) -> dict:
        """Names for the preview's mentions."""
        return {"roles": {str(R.id): {"name": R.name, "color": f"#{R.colour.value:06x}" if getattr(R.colour, "value", 0) else None} for R in guild.roles},
                "users": {str(member.id): member.display_name},
                "channels": {str(C.id): C.name for C in getattr(guild, "text_channels", [])}}

    # ---------------- giveaways ----------------

    async def GiveawayDraft(self, member, body: dict) -> dict:
        """The website's form -> the draft /sorteo crear builds (checked the same way)."""
        from core.community import ValidColor
        from core.web.fun import FunError, Now, ParseStart

        G_ = self.guild()
        Prize = str(body.get("prize") or "").strip()
        if not Prize:
            raise FunError(400, "Pon el premio.")
        if len(Prize) > 150:
            raise FunError(400, "El premio puede tener hasta 150 caracteres.")
        if body.get("ends"):
            Ends = ParseStart(str(body["ends"]), Now(), await self.offset())
        else:
            try:
                Ends = Now() + G.ParseDuration(str(body.get("duration") or ""))
            except ValueError as e:
                raise FunError(400, str(e))
        if not G.MIN_TIME - timedelta(seconds=5) <= Ends - Now() <= G.MAX_TIME:
            raise FunError(400, "La duración va de 1 minuto a 60 días.")
        try:
            Winners = int(1 if body.get("winners") in (None, "") else body["winners"])
            Cost = int(str(body.get("cost") or 0).replace(".", ""))
            Account, Joined, Claim = (int(body.get(K) or 0) for K in ("min_account_days", "min_member_days", "claim_hours"))
            AutoCoins, RoleDays = int(str(body.get("auto_coins") or 0).replace(".", "")), int(body.get("auto_role_days") or 0)
        except (TypeError, ValueError):
            raise FunError(400, "Ganadores, entrada, días, horas y monedas tienen que ser números.")
        if not 1 <= Winners <= G.MAX_WINNERS or Cost < 0:
            raise FunError(400, f"Ganadores de 1 a {G.MAX_WINNERS}, y la entrada no puede ser negativa.")
        if not (0 <= Account <= 3650 and 0 <= Joined <= 3650 and 0 <= Claim <= 168 and AutoCoins >= 0 and 0 <= RoleDays <= 3650):
            raise FunError(400, "Días hasta 3650, horas para reclamar hasta 168 y monedas positivas.")
        Description = str(body.get("description") or "").strip()[:800]
        from core.vip import TIERS

        Manual = " ".join(str(body.get("manual_prize") or "").split())
        if len(Manual) > G.MANUAL_MAX:
            raise FunError(400, f"El premio que entregas tú puede tener hasta {G.MANUAL_MAX} caracteres.")
        try:
            Secrets = G.ParseSecrets(body.get("secret_prizes"))
        except ValueError as e:
            raise FunError(400, str(e))
        Vip = str(body.get("auto_vip") or "") or None
        if Vip and Vip not in TIERS:
            raise FunError(400, "Ese tier VIP no existe.")
        try:
            VipDays = int(body.get("auto_vip_days") or 7)
        except (TypeError, ValueError):
            VipDays = 0
        if not 1 <= VipDays <= 365:
            raise FunError(400, "Los días de VIP van de 1 a 365.")
        Banner = str(body.get("banner") or "").strip()
        if Banner and not Banner.startswith(("http://", "https://")):
            raise FunError(400, "El banner tiene que ser un enlace https://.")
        Color = str(body.get("color") or "#BBA896").strip()
        if not ValidColor(Color):
            raise FunError(400, "El color va en hex, por ejemplo #BBA896.")
        Bonuses = []
        for B in body.get("bonuses") or []:
            Role = Ids([B.get("role")], 1, "más suerte", G_)
            try:
                X = G.ParseBonus(str(B.get("x")))
            except ValueError as e:
                raise FunError(400, str(e))
            if Role:
                Bonuses = [O for O in Bonuses if O["role"] != Role[0]] + [{"role": Role[0], "x": X}]
        if len(Bonuses) > G.MAX_ROLES:
            raise FunError(400, f"Como mucho {G.MAX_ROLES} roles con más suerte.")
        Conditions = [str(C).strip()[:G.CONDITION_MAX] for C in body.get("conditions") or [] if str(C).strip()]
        if len(Conditions) > G.MAX_CONDITIONS:
            raise FunError(400, f"Como mucho {G.MAX_CONDITIONS} requisitos de texto.")
        AutoRole = Ids([body.get("auto_role")], 1, "rol de premio", G_) if body.get("auto_role") else []
        if AutoRole:
            R = G_.get_role(AutoRole[0])
            Me = getattr(G_, "me", None)
            if getattr(R, "managed", False) or (Me is not None and R >= Me.top_role):
                raise FunError(400, "No puedo dar ese rol (es automático o está por encima del mío).")
        return {
            "prize": Prize, "description": Description, "duration_text": "1d", "ends_at": Ends, "winners": Winners, "cost": Cost,
            "json": await self.Json(body.get("json")), "banner": Banner, "color": Color if Color.startswith("#") else f"#{Color}",
            "ping": self.Ping(G_, body.get("ping")), "required": Ids(body.get("required"), G.MAX_ROLES, "necesitan", G_),
            "required_any": bool(body.get("required_any")),
            "blocked": Ids(body.get("blocked"), G.MAX_ROLES, "no pueden", G_), "bonuses": Bonuses,
            "channel": self.Channel(G_, body.get("channel"), "el canal del sorteo"), "phrase": str(body.get("phrase") or "") or random.choice(G.PHRASES),
            "conditions": Conditions, "min_account_days": Account, "min_member_days": Joined, "claim_hours": Claim,
            "auto_coins": AutoCoins, "auto_role": AutoRole[0] if AutoRole else None, "auto_role_days": RoleDays,
            "auto_vip": Vip, "auto_vip_days": VipDays, "manual_prize": Manual, "secret_prizes": Secrets, "source": "web",
        }

    def GiveawayDoc(self, member, d: dict) -> dict:
        """A giveaway as the cog would store it (for the preview)."""
        return {"_id": "PREVIEW0", "guild_id": self.guild().id, "channel_id": d["channel"], "host": member.id, "prize": d["prize"],
                "description": d["description"], "winners_count": d["winners"], "status": "active", "ends_at": d["ends_at"],
                "winners": [], **{K: d[K] for K in ("cost", "required", "required_any", "blocked", "bonuses", "json", "banner", "color", "phrase", "conditions",
                                                    "min_account_days", "min_member_days", "claim_hours", "auto_coins", "auto_role",
                                                    "auto_role_days", "auto_vip", "auto_vip_days", "manual_prize", "secret_prizes")}}

    def Giveaway(self, guild, doc: dict, count: int) -> dict:
        C = guild.get_channel(doc.get("channel_id") or 0)
        return {
            "id": doc["_id"], "prize": doc["prize"], "status": doc["status"], "ends": self.When(doc.get("ends_at")), "winners_count": doc["winners_count"],
            "count": count, "cost": doc.get("cost") or 0, "host": self.Person(guild, doc.get("host")), "channel": f"#{C.name}" if C else None,
            "winners": [self.Person(guild, U) for U in doc.get("winners") or []], "source": doc.get("source") or "discord",
            "link": f"https://discord.com/channels/{guild.id}/{doc['channel_id']}/{doc['message_id']}" if doc.get("message_id") else None,
        }

    def When(self, dt):
        from core.web.fun import Iso

        return Iso(dt)

    async def Giveaways(self, member) -> dict:
        await self.NeedPrizes(member)
        G_ = self.guild()
        Settings = await self.prize_settings() if self.prize_settings else {}
        Docs = await self.db[G.GIVEAWAYS].find({"guild_id": G_.id}).sort("created_at", -1).to_list(length=60)
        Out = []
        for Doc in Docs:
            if Doc["status"] == "active" or len([O for O in Out if O["status"] != "active"]) < RECENT:
                Out.append(self.Giveaway(G_, Doc, await self.db[G.ENTRIES].count_documents({"giveaway": Doc["_id"]})))
        return {
            "defaults": {"color": Settings.get("color") or "#BBA896", "banner": Settings.get("banner") or "",
                         "bonuses": [{"role": str(B["role"]), "x": B["x"]} for B in Settings.get("bonuses") or [] if G_.get_role(B["role"])]},
            "channels": self.Channels(G_), "roles": self.RoleList(G_), "template": GIVEAWAY,
            "vip_tiers": [{"id": T, "name": VipTiers()[T]["name"]} for T in VipOrder()],
            "active": [O for O in Out if O["status"] == "active"], "recent": [O for O in Out if O["status"] != "active"],
        }

    def RoleList(self, guild) -> list[dict]:
        return [{"id": str(R.id), "name": R.name} for R in sorted(guild.roles, key=lambda R: -R.position) if R.name != "@everyone" and not R.managed]

    async def GiveawayRender(self, member, body: dict) -> dict:
        from core.web.fun import FunError

        await self.NeedPrizes(member)
        d = await self.GiveawayDraft(member, body)
        try:
            return {"components": G.Components(self.GiveawayDoc(member, d), 0), **self.Context(self.guild(), member)}
        except ValueError as e:
            raise FunError(400, f"El diseño no sirve: {e}")

    async def GiveawayPreview(self, member, body: dict) -> dict:
        from core.web.fun import FunError

        Components = (await self.GiveawayRender(member, body))["components"]
        Why = await self.bot.dm(self.guild(), member, Components)
        if Why:
            raise FunError(400, Why)
        return {"ok": True, "message": "Te lo he mandado por MD."}

    async def GiveawayPublish(self, member, body: dict) -> dict:
        from core.web.fun import FunError

        await self.NeedPrizes(member)
        d = await self.GiveawayDraft(member, body)
        Gw, Text = await self.bot.gw_post(self.guild(), member, d)
        if not Gw:
            raise FunError(400, Text)
        return {"ok": True, "message": self.Names(self.guild(), Text).replace("`", "")}

    async def GiveawayAct(self, member, gw_id: str, action: str, body: dict) -> dict:
        from core.web.fun import FunError

        await self.NeedPrizes(member)
        G_ = self.guild()
        Doc = await self.db[G.GIVEAWAYS].find_one({"_id": str(gw_id).upper(), "guild_id": G_.id})
        if not Doc:
            raise FunError(404, "No encuentro ese sorteo.")
        if action == "end":
            if Doc["status"] != "active":
                raise FunError(409, "Ese sorteo ya no está en curso.")
            Text = await self.bot.gw_end(Doc["_id"], member.id)
        elif action == "reroll":
            try:
                Count = int(body.get("count") or 1)
            except (TypeError, ValueError):
                Count = 0
            if not 1 <= Count <= G.MAX_WINNERS:
                raise FunError(400, f"De 1 a {G.MAX_WINNERS} ganadores nuevos.")
            New, Text = await self.bot.gw_reroll(G_, Doc["_id"], Count)
            if not New:
                raise FunError(409, Text)
        elif action == "cancel":
            Text = await self.bot.gw_cancel(G_, Doc["_id"], member.id)
            if not Text.startswith("Cancelado"):
                raise FunError(409, Text)
        else:
            raise FunError(404, "No existe")
        return {"ok": True, "message": self.Names(G_, Text)}

    # ---------------- drops ----------------

    async def DropDraft(self, member, body: dict) -> dict:
        from core.web.fun import FunError, Now, ParseStart

        G_ = self.guild()
        At = ParseStart(str(body["when"]), Now(), await self.offset()) if body.get("when") else None
        try:
            Drop = D.Check({**body, "at": At}, Now())
        except ValueError as e:
            raise FunError(400, str(e))
        Role = Ids([body.get("role")], 1, "rol de premio", G_) if body.get("role") else []
        if Role:
            R = G_.get_role(Role[0])
            Me = getattr(G_, "me", None)
            if getattr(R, "managed", False) or (Me is not None and R >= Me.top_role):
                raise FunError(400, "No puedo dar ese rol (es automático o está por encima del mío).")
        Channel = self.Channel(G_, body.get("channel"), "el canal del drop")
        Announce = self.Channel(G_, body.get("announce_channel") or Channel, "el canal del anuncio") if body.get("announce") else None
        return {"drop": {**Drop, "role": Role[0] if Role else None}, "channel": Channel, "announce": Announce,
                "ping": self.Ping(G_, body.get("ping")), "json": await self.Json(body.get("json"))}

    def DropDoc(self, member, d: dict) -> dict:
        return {"_id": "PREVIEW0", "guild_id": self.guild().id, "host": member.id, **d["drop"], "channel_id": d["channel"],
                "json": d["json"], "status": "live", "started_at": d["drop"]["at"], "winners": [], "entries": []}

    def Drop(self, guild, doc: dict) -> dict:
        C = guild.get_channel(doc.get("channel_id") or 0)
        Ref = doc.get("signal") or doc.get("announce")
        return {
            "id": doc["_id"], "prize": doc["prize"], "mode": doc["mode"], "mode_name": D.MODES[doc["mode"]], "keyword": doc.get("keyword"),
            "status": doc["status"], "at": self.When(doc.get("at")), "ends": self.When(D.Ends(doc)) if doc["status"] == "live" else None,
            "winners_count": doc["winners_count"], "coins": doc.get("coins") or 0, "channel": f"#{C.name}" if C else None,
            "host": self.Person(guild, doc.get("host")), "winners": [self.Person(guild, U) for U in doc.get("winners") or []],
            "entries": len(doc.get("entries") or []), "tries": len(doc.get("tried") or []),
            "notes": [self.Names(guild, N) for N in doc.get("given") or []],
            "link": f"https://discord.com/channels/{guild.id}/{Ref['channel']}/{Ref['id']}" if Ref else None,
        }

    async def Drops(self, member) -> dict:
        await self.NeedPrizes(member)
        G_ = self.guild()
        Docs = await self.db[D.DROPS].find({"guild_id": G_.id}).sort("created_at", -1).to_list(length=60)
        Open = [self.Drop(G_, X) for X in Docs if X["status"] in ("scheduled", "live")]
        Done = [self.Drop(G_, X) for X in Docs if X["status"] not in ("scheduled", "live")][:RECENT]
        return {"channels": self.Channels(G_), "roles": self.RoleList(G_), "template": DROP, "modes": D.MODES,
                "windows": D.DEFAULT_WINDOW, "open": Open, "recent": Done}

    async def DropRender(self, member, body: dict) -> dict:
        from core.web.fun import FunError

        await self.NeedPrizes(member)
        d = await self.DropDraft(member, body)
        Doc = self.DropDoc(member, d)
        try:
            return {"announcement": D.Announcement(Doc), "signal": D.Signal(Doc), **self.Context(self.guild(), member)}
        except ValueError as e:
            raise FunError(400, f"El diseño no sirve: {e}")

    async def DropPreview(self, member, body: dict) -> dict:
        from core.web.fun import FunError

        R = await self.DropRender(member, body)
        Why = await self.bot.dm(self.guild(), member, R["announcement"])
        if Why:
            raise FunError(400, Why)
        return {"ok": True, "message": "Te he mandado el anuncio por MD."}

    async def DropCreate(self, member, body: dict) -> dict:
        from core.web.fun import FunError

        await self.NeedPrizes(member)
        d = await self.DropDraft(member, body)
        Doc, Text = await self.bot.drop_create(self.guild(), member, d["drop"], d["channel"], d["announce"], d["ping"], d["json"])
        if not Doc:
            raise FunError(400, Text)
        return {"ok": True, "message": Text}

    async def DropAct(self, member, drop_id: str, action: str) -> dict:
        from core.web.fun import FunError

        await self.NeedPrizes(member)
        G_ = self.guild()
        Doc = await self.db[D.DROPS].find_one({"_id": str(drop_id).upper(), "guild_id": G_.id})
        if not Doc:
            raise FunError(404, "No encuentro ese drop.")
        if action == "cancel":
            if not await self.bot.drop_cancel(G_, Doc["_id"], member.id):
                raise FunError(409, "Ese drop ya terminó.")
            return {"ok": True, "message": "Drop cancelado."}
        if action == "close":
            if Doc["status"] != "live":
                raise FunError(409, "Solo se cierra un drop que está en marcha.")
            await self.bot.drop_close(Doc, member.id)
            return {"ok": True, "message": "Drop cerrado."}
        raise FunError(404, "No existe")
