"""
The Plaza's chat, tied to a Discord channel: what you write in the Plaza goes to the channel through a webhook (your
name and your Discord picture), and what is written in the channel shows up in the Plaza.

- /plaza chat #canal (cogs/Modules/plaza.py) creates the webhook and saves it here (collection plaza_chat).
- The website posts with POST /api/plaza/say. The Worker then tells the live room (web/worker/plaza.js).
- Messages in the channel reach the live room through the Worker too (Push), signed with WEB_SECRET.

Rules (chosen by the server): no links, a basic NSFW filter (insults are moderated by hand), 200 characters, one
message every 3 seconds, nobody in timeout, and no pings (@everyone, roles or people never notify from the Plaza).
"""

import logging
import os
import re
import time
import unicodedata

import aiohttp
import discord

logger = logging.getLogger(__name__)

COLLECTION = "plaza_chat"
MAX_LEN = 200
EVERY = 3.0  # seconds between two messages of the same person
FROM_DISCORD_MAX = 300
WEBHOOK_NAME = "Plaza de LOJI"


class ChatError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# ---------------- what may be said ----------------
LINK = re.compile(
    r"(https?://|www\.|discord\.gg/|discord(app)?\.com/invite|"
    r"\b[\w-]+\.(com|net|org|gg|io|xyz|me|ly|co|es|mx|ar|cl|pe|tv|app|link|site|club|ru|tk|info|online|store|shop)\b)",
    re.IGNORECASE)

# Basic NSFW only. Insults are left to the staff, as the server asked.
# STEMS match the start of a word (porn -> porno, pornhub); WORDS must be the whole word (so "cocktail", "Penélope"
# or "Vergara" are fine).
STEMS = (
    "porn", "hentai", "nsfw", "onlyfans", "desnud", "follar", "follando", "follame", "masturb", "orgasm",
    "blowjob", "handjob", "cumshot", "violacion", "zoofil", "pedofil", "sexting", "xvideos", "lolicon", "shotacon",
)
WORDS = {
    "xxx", "nudes", "pene", "penes", "polla", "pollas", "verga", "vergas", "vagina", "vaginas", "chocho", "tetas",
    "mamada", "mamadas", "pussy", "dick", "dicks", "cock", "cocks", "boobs", "tits", "violar", "rape", "milf",
    "cojer", "cogerte", "chupamela", "chupala",
}
LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})


def Plain(text: str) -> str:
    """lowercase, no accents, numbers read as letters, and stretched letters squeezed (pooorn -> porn)."""
    T = unicodedata.normalize("NFKD", text.lower())
    T = "".join(C for C in T if not unicodedata.combining(C)).translate(LEET)
    return re.sub(r"(.)\1{2,}", r"\1", T)


def Words(text: str) -> list[str]:
    T = Plain(text)
    # also catch it written with dots or spaces between letters (p.o.r.n, p o r n)
    Glued = re.sub(r"\b(\w)[\s.\-_*]+(?=\w\b)", r"\1", T)
    return re.findall(r"[a-z]+", T) + re.findall(r"[a-z]+", Glued)


def IsNsfw(text: str) -> bool:
    return any(W in WORDS or W.startswith(STEMS) for W in Words(text))


def Clean(text) -> str:
    """The message as it will be posted, or ChatError with the reason."""
    T = re.sub(r"\s+", " ", str(text or "")).strip()
    if not T:
        raise ChatError("Escribe algo.")
    if len(T) > MAX_LEN:
        raise ChatError(f"Máximo {MAX_LEN} caracteres.")
    if LINK.search(T):
        raise ChatError("En la Plaza no se pueden poner enlaces.")
    if IsNsfw(T):
        raise ChatError("Ese mensaje no se puede enviar.")
    # mentions never ping, and they don't even look like one
    T = re.sub(r"@(everyone|here)", "@​\\1", T)
    T = re.sub(r"<(@[!&]?|#)(\d+)>", r"\1\2", T)
    return T


def WebhookName(name: str) -> str:
    """Discord refuses webhook names with "discord" or "clyde" in them."""
    N = re.sub(r"(?i)discord", "Disc0rd", str(name or "Alguien"))
    N = re.sub(r"(?i)clyde", "Clyd3", N).strip() or "Alguien"
    return N[:80]


def FromDiscord(message) -> str:
    """A channel message as plain text for the Plaza (names instead of mentions, :emoji:, 📷 for images)."""
    T = message.clean_content or ""
    T = re.sub(r"<a?:(\w+):\d+>", r":\1:", T)
    Extra = []
    if message.attachments:
        Extra.append("📷 imagen")
    if getattr(message, "stickers", None):
        Extra.append("🏷️ sticker")
    T = " ".join([re.sub(r"\s+", " ", T).strip(), *Extra]).strip()
    return T[:FROM_DISCORD_MAX - 1] + "…" if len(T) > FROM_DISCORD_MAX else T


def Avatar(member) -> str:
    try:
        return member.display_avatar.replace(size=64, format="png").url
    except Exception:
        return str(getattr(getattr(member, "display_avatar", None), "url", "") or "")


# ---------------- the link to the channel ----------------
class PlazaChat:
    def __init__(self, db, bot=None):
        self.db = db
        self.col = db[COLLECTION]
        self.bot = bot
        self.last: dict[int, float] = {}  # user -> when they last wrote
        self.http: aiohttp.ClientSession | None = None
        self.cache: dict[int, dict | None] = {}  # guild -> its link (every Discord message looks it up)

    async def Get(self, guild_id: int) -> dict | None:
        if guild_id not in self.cache:
            self.cache[guild_id] = await self.col.find_one({"_id": guild_id})
        return self.cache[guild_id]

    async def Connect(self, channel) -> dict:
        """Creates (or reuses) LOJI's webhook in the channel and saves it."""
        Hook = None
        for W in await channel.webhooks():
            if W.name == WEBHOOK_NAME and W.token:
                Hook = W
                break
        if not Hook:
            Hook = await channel.create_webhook(name=WEBHOOK_NAME, reason="Chat de la Plaza")
        Doc = {"channel_id": channel.id, "webhook_id": Hook.id, "webhook_token": Hook.token}
        await self.col.update_one({"_id": channel.guild.id}, {"$set": Doc}, upsert=True)
        self.cache[channel.guild.id] = {"_id": channel.guild.id, **Doc}
        return Doc

    async def Disconnect(self, guild_id: int):
        await self.col.delete_one({"_id": guild_id})
        self.cache[guild_id] = None

    async def Status(self, guild) -> dict:
        Doc = await self.Get(guild.id) if guild else None
        if not Doc:
            return {"on": False}
        Find = getattr(guild, "get_channel", None)
        C = Find(Doc["channel_id"]) if Find else None
        return {"on": True, "channel": getattr(C, "name", None)}

    async def Say(self, member, text) -> dict:
        """A message from the Plaza: checks it, posts it in the channel as the member, and returns it for the room."""
        Doc = await self.Get(member.guild.id)
        if not Doc:
            raise ChatError("El chat de la Plaza está apagado.", 409)
        Until = getattr(member, "timed_out_until", None) or getattr(member, "communication_disabled_until", None)
        if Until and Until.timestamp() > time.time():
            raise ChatError("Estás en timeout en Discord: no puedes escribir hasta que termine.", 403)
        Now = time.monotonic()
        if Now - self.last.get(member.id, -EVERY) < EVERY:
            raise ChatError("Más despacio: espera un par de segundos.", 429)
        Text = Clean(text)
        self.last[member.id] = Now
        Message = {"id": str(member.id), "name": member.display_name, "avatar": Avatar(member), "text": Text,
                   "from": "plaza", "mid": None, "ts": int(time.time() * 1000)}
        Hook = discord.Webhook.partial(Doc["webhook_id"], Doc["webhook_token"], client=self.bot) if self.bot else None
        if Hook:
            try:
                Sent = await Hook.send(Text, username=WebhookName(member.display_name), avatar_url=Message["avatar"] or None,
                                       allowed_mentions=discord.AllowedMentions.none(), wait=True)
                Message["mid"] = str(Sent.id)
            except discord.NotFound:
                await self.Disconnect(member.guild.id)
                raise ChatError("El canal del chat ya no existe: el staff tiene que volver a elegirlo.", 409)
            except discord.HTTPException as e:
                logger.warning(f"[Plaza] webhook failed: {e}")
                raise ChatError("Discord no aceptó el mensaje. Prueba otra vez.", 502)
        return Message

    async def Announce(self, guild_id: int, text: str):
        """A message from the Plaza itself (a legendary catch...): in the channel and in the Plaza's chat."""
        Doc = await self.Get(guild_id)
        if not Doc:
            return
        Mid = None
        if self.bot:
            try:
                Sent = await discord.Webhook.partial(Doc["webhook_id"], Doc["webhook_token"], client=self.bot).send(
                    text, username=WEBHOOK_NAME, allowed_mentions=discord.AllowedMentions.none(), wait=True)
                Mid = str(Sent.id)
            except discord.HTTPException as e:
                logger.warning(f"[Plaza] announce failed: {e}")
        await self.Push({"t": "say", "id": "plaza", "name": WEBHOOK_NAME, "avatar": None, "text": text[:FROM_DISCORD_MAX],
                         "from": "plaza", "mid": Mid, "ts": int(time.time() * 1000)})

    # ---------------- Discord -> Plaza ----------------
    def IsOurs(self, doc: dict, message) -> bool:
        return message.webhook_id is not None and message.webhook_id == doc.get("webhook_id")

    async def Push(self, event: dict) -> bool:
        """Sends an event to the live room through the website's Worker, signed with WEB_SECRET."""
        Url = (os.getenv("WEB_PUBLIC_URL") or "").strip().rstrip("/")
        Secret = os.getenv("WEB_SECRET", "").strip()
        if not Url or not Secret:
            return False
        if not self.http or self.http.closed:
            self.http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10))
        try:
            async with self.http.post(f"{Url}/api/plaza/discord", json=event, headers={"x-loji-secret": Secret}) as R:
                if R.status >= 300:
                    logger.warning(f"[Plaza] push answered {R.status}")
                return R.status < 300
        except (aiohttp.ClientError, TimeoutError) as e:
            logger.warning(f"[Plaza] push failed: {e}")
            return False

    async def Close(self):
        if self.http and not self.http.closed:
            await self.http.close()


_chat: PlazaChat | None = None


def Chat(db=None, bot=None) -> PlazaChat:
    """The one PlazaChat the cog and the website share (they need the same rate limit)."""
    global _chat
    if _chat is None:
        _chat = PlazaChat(db, bot)
    return _chat
