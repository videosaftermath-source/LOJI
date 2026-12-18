"""
Entretenimiento: the website's side of /evento. The tab is only for the growth team (GROWTH_ROLE); inside it,
every action asks what Discord asks: running events needs admin or the events team role from
/config → Crecimiento y Entretenimiento → Eventos (the same rule as /evento). Everything goes through the same code
as Discord (cogs/Modules/Growth/events.py): the same draft, the same announcement, prizes and history.

  overview  -> what you may use, the settings it needs, the open events, your drafts and the history
  save      -> create or change your draft (title, text, date, prizes, sign-up, slots, Discord event, JSON, banner)
  render    -> the announcement's components, for the live preview on the page
  preview   -> the announcement exactly as it will look, sent to you by DM (like 👁️ Vista previa)
  publish   -> /evento crear → 📤 Publicar
  discard   -> 🗑️ Descartar
  finish    -> /evento finalizar (winners in order: 1º, 2º, 3º…)
  cancel    -> /evento cancelar

The Discord side is passed in (bot), so this file needs no Discord and the tests can fake it.
"""

import base64
import re
from datetime import datetime, timedelta, timezone

from core.events import EVENTS, Aware, ParsePrizes, ResolveRoles
from core.web import profile as P
from core.web.fun_anime import Anime, CanAnime
from core.web.fun_prizes import CanPrizes, Prizes

BANNER_MAX = 8 * 1024 * 1024
TITLE_MAX, TEXT_MAX, PRIZES_MAX, JSON_MAX = 100, 2000, 1000, 40_000
HISTORY = 30
GROWTH_ROLE = 1498101210761138176  # Crecimiento Inc: the only ones who see the tab
LOCAL = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})")
IMAGES = {b"\x89PNG": "png", b"\xff\xd8\xff": "jpg", b"GIF8": "gif", b"RIFF": "webp"}
ROLE = re.compile(r"<@&(\d{15,21})>")

# A starting point for the team's own design: Components V2 with every variable and the buttons.
TEMPLATE = """{
  "components": [
    {
      "type": 17,
      "accent_color": 12298390,
      "components": [
        {"type": 10, "content": "## 🎉 {titulo}\\n{descripcion}"},
        {"type": 14},
        {"type": 10, "content": "### 📅 Cuándo\\n{fecha}"},
        {"type": 10, "content": "### 🏆 Premios\\n{premios}"},
        {"type": 10, "content": "### 👥 Inscritos · {inscritos}"},
        {"type": 10, "content": "{botones}"},
        {"type": 10, "content": "-# Organiza {organiza} · {server}"}
      ]
    }
  ]
}
"""


class FunError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def Now() -> datetime:
    return datetime.now(timezone.utc)


def Iso(dt) -> str | None:
    return Aware(dt).isoformat() if isinstance(dt, datetime) else None


def IsGrowth(member) -> bool:
    return any(R.id == GROWTH_ROLE for R in getattr(member, "roles", []))


def CanRunEvents(member, settings: dict) -> bool:
    """The same rule as /evento (cogs/Modules/Growth/events.CanRun)."""
    from core.ticket_access import IsAdmin

    return IsAdmin(member) or any(R.id == settings.get("organizer_role") for R in getattr(member, "roles", []))


def ParseStart(text: str, now: datetime, utc_offset: int) -> datetime:
    """'2026-12-20T18:00' from the page's date picker (server time), or what /evento accepts: '05/12 18:00', '2d'…"""
    from core.mail.tasks import ParseDeadline

    Text = (text or "").strip()
    Match = LOCAL.match(Text)
    try:
        if Match:
            Y, Mo, D, H, Mi = (int(X) for X in Match.groups())
            When = datetime(Y, Mo, D, H, Mi, tzinfo=timezone.utc) - timedelta(hours=utc_offset)
            if When <= now:
                raise ValueError
            return When
        return ParseDeadline(Text, now, utc_offset)
    except ValueError:
        raise FunError(400, "La fecha tiene que ser futura. Usa el calendario, o `05/12 18:00`, `2d`, `3h`…")


def Banner(data_url: str) -> tuple[bytes, str]:
    """A data URL from the page -> (bytes, extension). Only real images under 8 MB."""
    try:
        Head, Data = data_url.split(",", 1)
        Raw = base64.b64decode(Data, validate=True)
    except (ValueError, TypeError):
        raise FunError(400, "No pude leer el banner.")
    if len(Raw) > BANNER_MAX:
        raise FunError(400, "El banner tiene que pesar menos de 8 MB.")
    for Magic, Ext in IMAGES.items():
        if Raw.startswith(Magic) and (Ext != "webp" or Raw[8:12] == b"WEBP"):
            return Raw, Ext
    raise FunError(400, "El banner tiene que ser una imagen (PNG, JPG, GIF o WEBP).")


class WebFun(Prizes, Anime):
    def __init__(self, db, guild, settings, offset, bot, prize_settings=None, anime_settings=None, anime_save=None):
        """guild() -> the server; settings() -> the events settings; offset() -> the server's UTC offset in hours;
        bot -> the Discord side: publish(guild, event) -> text, preview(guild, event, member) -> '' or why not,
        components(guild, event) -> list, finish(guild, event, winners, member, settings) -> (lines, manual),
        cancel(guild, event, member, settings); and for giveaways and drops (core/web/fun_prizes.py): dm(guild, member,
        components), gw_post, gw_end, gw_reroll, gw_cancel, drop_create, drop_cancel, drop_close.
        prize_settings() -> the giveaway settings (default color, banner and bonuses). anime_settings() / anime_save(changes)
        -> the anime settings (core/web/fun_anime.py), with bot.anime_refresh, anime_publish and anime_image."""
        self.db = db
        self.guild = guild
        self.settings = settings
        self.offset = offset
        self.bot = bot
        self.prize_settings = prize_settings
        self.anime_settings, self.anime_save = anime_settings, anime_save

    async def Access(self, member) -> dict:
        Growth = IsGrowth(member)
        Prizes_ = Growth and CanPrizes(member)
        Anime_ = Growth and bool(self.anime_settings) and CanAnime(member, await self.anime_settings())
        return {"any": Growth, "events": Growth and CanRunEvents(member, await self.settings()), "giveaways": Prizes_, "drops": Prizes_,
                "anime": Anime_}

    async def Need(self, member) -> dict:
        Settings = await self.settings()
        if not IsGrowth(member):
            raise FunError(403, "Entretenimiento es solo para el equipo de Crecimiento.")
        if not CanRunEvents(member, Settings):
            raise FunError(403, "Solo el equipo de eventos (o la administración) gestiona eventos.")
        return Settings

    # ---------- reading ----------

    def Person(self, guild, user_id) -> dict:
        M = guild.get_member(int(user_id)) if guild and user_id else None
        return {"id": str(user_id) if user_id else None, "name": M.display_name if M else "Usuario que se fue",
                "avatar": P.Avatar(M) if M else None}

    def Names(self, guild, text: str) -> str:
        """Mentions in stored text -> plain names for the page."""
        def Role(m):
            R = guild.get_role(int(m.group(1))) if guild else None
            return f"@{R.name}" if R else "@rol"

        def User(m):
            M = guild.get_member(int(m.group(1))) if guild else None
            return f"@{M.display_name}" if M else "@alguien"

        def Channel(m):
            C = guild.get_channel(int(m.group(1))) if guild else None
            return f"#{C.name}" if C else "#canal"

        return re.sub(r"<#(\d+)>", Channel, re.sub(r"<@!?(\d+)>", User, ROLE.sub(Role, text or "")))

    def Event(self, guild, doc: dict, people: bool = False) -> dict:
        Prizes = doc.get("prizes") or []
        Ref = doc.get("message")
        Out = {
            "id": doc["_id"], "title": doc["title"], "description": doc.get("description") or "", "start": Iso(doc.get("start")),
            "status": doc.get("status"), "signup": bool(doc.get("signup")), "slots": doc.get("slots"), "native": bool(doc.get("native")),
            "voice": str(doc["voice"]) if doc.get("voice") else None, "json": doc.get("json") or "", "banner": bool(doc.get("banner")),
            "prizes": [{"place": X["place"], "text": self.Names(guild, X["text"]), "coins": X["coins"]} for X in Prizes],
            "prizes_text": "\n".join(f"{X['place']}: {self.Names(guild, X['text'])}" for X in Prizes),
            "count": len(doc.get("participants") or []), "organizer": self.Person(guild, doc.get("organizer")),
            "link": f"https://discord.com/channels/{guild.id}/{Ref['channel']}/{Ref['id']}" if guild and Ref else None,
            "results": [self.Names(guild, L) for L in doc.get("results") or []],
            "manual": [self.Names(guild, L) for L in doc.get("manual") or []],
            "finished_at": Iso(doc.get("finished_at")),
        }
        if people:
            Out["participants"] = [self.Person(guild, U) for U in doc.get("participants") or []]
            Out["winners"] = [self.Person(guild, U) for U in doc.get("winners") or []]
        return Out

    async def Overview(self, member) -> dict:
        Access = await self.Access(member)
        if not Access["any"]:
            raise FunError(403, "Entretenimiento es solo para el equipo de Crecimiento.")
        if not Access["events"]:  # in the tab, but Discord doesn't let them run events
            return {"access": Access, "settings": {"utc_offset": await self.offset()}}
        Settings = await self.Need(member)
        G = self.guild()
        Docs = await self.db[EVENTS].find({"guild_id": G.id, "$or": [
            {"status": {"$in": ["open", "finished", "cancelled"]}}, {"status": "draft", "organizer": member.id}]}).to_list(length=None)
        Docs.sort(key=lambda D: Aware(D["start"]), reverse=True)
        Open = sorted((D for D in Docs if D["status"] == "open"), key=lambda D: Aware(D["start"]))
        Month: dict[int, int] = {}
        for D in Docs:
            if D["status"] == "finished" and Aware(D.get("finished_at") or D["start"]) >= Now() - timedelta(days=30):
                Month[D["organizer"]] = Month.get(D["organizer"], 0) + 1
        Channel = G.get_channel(Settings.get("channel") or 0)
        Ping = G.get_role(Settings.get("ping_role") or 0)
        return {
            "access": await self.Access(member),
            "settings": {"channel": f"#{Channel.name}" if Channel else None, "ping": f"@{Ping.name}" if Ping else None,
                         "remind_minutes": Settings.get("remind_minutes"), "color": Settings.get("color"), "utc_offset": await self.offset()},
            "voice": [{"id": str(C.id), "name": C.name, "stage": C.__class__.__name__ == "StageChannel"}
                      for C in getattr(G, "voice_channels", []) + getattr(G, "stage_channels", [])],
            "roles": [{"id": str(R.id), "name": R.name} for R in sorted(G.roles, key=lambda R: -R.position)
                      if R.name != "@everyone" and not R.managed],
            "open": [self.Event(G, D, people=True) for D in Open],
            "drafts": [self.Event(G, D) for D in Docs if D["status"] == "draft"],
            "history": [self.Event(G, D, people=True) for D in Docs if D["status"] in ("finished", "cancelled")][:HISTORY],
            "organizers": [{**self.Person(G, U), "count": N} for U, N in sorted(Month.items(), key=lambda X: -X[1])],
            "template": TEMPLATE,
        }

    # ---------- drafts ----------

    async def Draft(self, member, event_id: str) -> dict:
        Doc = await self.db[EVENTS].find_one({"_id": str(event_id), "guild_id": self.guild().id})
        if not Doc or Doc["status"] != "draft" or Doc["organizer"] != member.id:
            raise FunError(404, "Ese borrador no existe o no es tuyo.")
        return Doc

    async def Save(self, member, body: dict) -> dict:
        """Creates the draft (no id) or changes yours. Every field is checked like the Discord form."""
        from core.community import ParseCardJson
        from core.economy.shop import NewId

        await self.Need(member)
        G = self.guild()
        Old = await self.Draft(member, body["id"]) if body.get("id") else None
        Title = str(body.get("title") or "").strip()[:TITLE_MAX]
        Text = str(body.get("description") or "").strip()[:TEXT_MAX]
        if not Title or not Text:
            raise FunError(400, "Pon un título y una descripción.")
        Start = ParseStart(str(body.get("start") or ""), Now(), await self.offset())
        try:
            Prizes = ParsePrizes(ResolveRoles(str(body.get("prizes") or "")[:PRIZES_MAX], [(R.id, R.name) for R in G.roles]))
        except ValueError as e:
            raise FunError(400, str(e))
        Json = str(body.get("json") or "").strip()
        if len(Json) > JSON_MAX:
            raise FunError(400, "El JSON es demasiado largo.")
        if Json:
            try:
                ParseCardJson(Json)
            except ValueError as e:
                raise FunError(400, f"Diseño JSON: {e}")
        Slots = body.get("slots")
        if Slots in ("", None, 0):
            Slots = None
        else:
            try:
                Slots = int(Slots)
            except (TypeError, ValueError):
                Slots = -1
            if not 1 <= Slots <= 5000:
                raise FunError(400, "Las plazas van de 1 a 5000 (o vacío, sin límite).")
        Voice = None
        if body.get("voice"):
            Channel = G.get_channel(int(body["voice"])) if str(body["voice"]).isdigit() else None
            if not Channel or Channel.__class__.__name__ not in ("VoiceChannel", "StageChannel"):
                raise FunError(400, "Ese canal de voz no existe.")
            Voice = Channel.id
        Fields = {"title": Title, "description": Text, "start": Start, "prizes": Prizes, "signup": bool(body.get("signup", True)) or bool(Slots),
                  "slots": Slots, "native": bool(body.get("native")) or bool(Voice), "voice": Voice, "json": Json or None}
        Id = Old["_id"] if Old else NewId(8)
        if body.get("banner"):
            from bson.binary import Binary

            Raw, Ext = Banner(str(body["banner"]))
            await self.db[EVENTS + "_banners"].update_one({"_id": Id}, {"$set": {"data": Binary(Raw)}}, upsert=True)
            Fields["banner"] = f"evento.{Ext}"
        elif body.get("banner_remove"):
            await self.db[EVENTS + "_banners"].delete_one({"_id": Id})
            Fields["banner"] = None
        if Old:
            await self.db[EVENTS].update_one({"_id": Id}, {"$set": Fields})
        else:
            await self.db[EVENTS].insert_one({"_id": Id, "guild_id": G.id, "organizer": member.id, "banner": None, "participants": [],
                                              "status": "draft", "created_at": Now(), "source": "web", **Fields})
        return self.Event(G, await self.db[EVENTS].find_one({"_id": Id}))

    async def Render(self, member, event_id: str) -> dict:
        await self.Need(member)
        Doc = await self.Draft(member, event_id)
        G = self.guild()
        Names = {}
        for R in G.roles:
            Names[str(R.id)] = {"name": R.name, "color": f"#{R.colour.value:06x}" if getattr(R.colour, "value", 0) else None}
        People = {str(M.id): M.display_name for M in [member, G.get_member(Doc["organizer"])] if M}
        return {"components": await self.bot.components(G, Doc), "roles": Names, "users": People}

    async def Preview(self, member, event_id: str) -> dict:
        await self.Need(member)
        Doc = await self.Draft(member, event_id)
        Why = await self.bot.preview(self.guild(), Doc, member)
        if Why:
            raise FunError(400, Why)
        return {"ok": True, "message": "Te la he mandado por MD."}

    async def Publish(self, member, event_id: str) -> dict:
        await self.Need(member)
        Doc = await self.Draft(member, event_id)
        if Aware(Doc["start"]) <= Now():
            raise FunError(400, "La fecha ya pasó: cámbiala antes de publicar.")
        Text = await self.bot.publish(self.guild(), Doc)
        if not Text.startswith("✅"):
            raise FunError(400, Text.lstrip("❌ ").strip())
        return {"ok": True, "message": Text.replace("✅ ", ""), "event": self.Event(self.guild(), await self.db[EVENTS].find_one({"_id": Doc["_id"]}), people=True)}

    async def Discard(self, member, event_id: str) -> dict:
        await self.Need(member)
        Doc = await self.Draft(member, event_id)
        await self.db[EVENTS].delete_one({"_id": Doc["_id"], "status": "draft"})
        await self.db[EVENTS + "_banners"].delete_one({"_id": Doc["_id"]})
        return {"ok": True}

    async def BannerOf(self, member, event_id: str) -> bytes | None:
        await self.Need(member)
        Doc = await self.db[EVENTS + "_banners"].find_one({"_id": str(event_id)})
        return bytes(Doc["data"]) if Doc else None

    # ---------- open events ----------

    async def Close(self, member, event_id: str, status: str) -> tuple[dict, dict]:
        Settings = await self.Need(member)
        Doc = await self.db[EVENTS].find_one_and_update({"_id": str(event_id), "guild_id": self.guild().id, "status": "open"},
                                                        {"$set": {"status": status, "finished_at": Now()}}, return_document=True)
        if not Doc:
            raise FunError(409, "Ese evento no está abierto (¿ya se finalizó?).")
        return Doc, Settings

    async def Finish(self, member, event_id: str, body: dict) -> dict:
        Winners = list(dict.fromkeys(int(W) for W in body.get("winners") or [] if str(W).isdigit() and 15 <= len(str(W)) <= 21))
        if len(Winners) > 10:
            raise FunError(400, "Como mucho 10 ganadores (los puestos van del 1 al 10).")
        Doc, Settings = await self.Close(member, event_id, "finished")
        Lines, Manual = await self.bot.finish(self.guild(), Doc, Winners, member, Settings)
        G = self.guild()
        return {"ok": True, "results": [self.Names(G, L) for L in Lines], "manual": [self.Names(G, L) for L in Manual]}

    async def Cancel(self, member, event_id: str) -> dict:
        Doc, Settings = await self.Close(member, event_id, "cancelled")
        await self.bot.cancel(self.guild(), Doc, member, Settings)
        return {"ok": True}
