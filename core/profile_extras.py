"""
More on a member's profile, shared by /perfil in Discord and the website (both read the same documents):

- Color: the embed's color (and the card's accent). Chosen by the member, or their rank role's color when they chose
  none. Kept on their card (collection profile_cards, field "color").
- Records: their best marks in the Plaza's games (Atrapabolsas, the mine cart, the ramen stall, fishing), with their
  place in the server; first place gets a crown.
- Song: their own song on the profile, a YouTube, Spotify or SoundCloud link. Putting one (or changing it) costs
  SONG_PRICE coins; taking it off is free. Staff can take one off (/tarjeta quitar-cancion).
- Status: where they are right now on the website (the Plaza, a game, a house, the casino) and when they were last
  seen, on the website or in Discord (collection member_seen). They can hide it (field "hide_status" on their card).
"""

import re
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, quote, urlparse

from core.city import wallet as J
from core.economy.service import InsufficientFunds

CARDS = "profile_cards"
SEEN = "member_seen"
SONG_PRICE = 1000
NOW_FOR = timedelta(minutes=3)  # "right now" while the page said where it is this recently
TOUCH_EVERY = 60  # seconds: last seen is written at most this often per member


def Key(guild_id: int, user_id: int) -> str:
    return f"{guild_id}:{user_id}"


def Now() -> datetime:
    return datetime.now(timezone.utc)


def Aware(at):
    if isinstance(at, datetime) and at.tzinfo is None:
        return at.replace(tzinfo=timezone.utc)
    return at


class ProfileError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# ---------------- color ----------------


def ParseColor(value) -> int | None:
    """'#c41e28', 'c41e28', '#abc' or a number -> 0xRRGGBB. Empty, None or 'rol' -> None (the role's color)."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        if 0 <= value <= 0xFFFFFF:
            return value
        raise ProfileError("Ese color no existe.")
    Text = str(value).strip().lower().lstrip("#")
    if Text in ("", "rol", "role", "none"):
        return None
    if re.fullmatch(r"[0-9a-f]{3}", Text):
        Text = "".join(C * 2 for C in Text)
    if not re.fullmatch(r"[0-9a-f]{6}", Text):
        raise ProfileError("Escribe el color en hexadecimal, como #c41e28.")
    return int(Text, 16)


def Hex(color: int | None) -> str | None:
    return f"#{color:06x}" if isinstance(color, int) else None


def Rgb(color: int) -> tuple:
    return ((color >> 16) & 255, (color >> 8) & 255, color & 255)


def CardColor(card: dict | None) -> int | None:
    C = (card or {}).get("color")
    return C if isinstance(C, int) and not isinstance(C, bool) and 0 <= C <= 0xFFFFFF else None


# ---------------- records ----------------

# (game, collection, field, name, what the number is)
GAMES = (
    ("sacos", "plaza_sacks", "best", "Atrapabolsas", "monedas en una partida"),
    ("vias", "plaza_cart", "best", "Vías del Sótano", "puntos"),
    ("ramen", "plaza_ramen", "best", "Puesto de ramen", "monedas en un turno"),
    ("pesca", "plaza_fishing", "caught", "Pesca", "peces pescados"),
)


async def Records(db, guild_id: int, user_id: int) -> list[dict]:
    """Their marks in the Plaza's games (only the ones they've played), with their place: 1 is the best."""
    Out = []
    for Game, Coll, Field, Name, Unit in GAMES:
        D = await db[Coll].find_one({"_id": Key(guild_id, user_id)}, {Field: 1}) or {}
        Value = int(D.get(Field) or 0)
        if Value <= 0:
            continue
        Rank = await db[Coll].count_documents({"guild_id": guild_id, Field: {"$gt": Value}}) + 1
        Out.append({"game": Game, "name": Name, "unit": Unit, "value": Value, "rank": Rank, "top": Rank == 1})
    return Out


# ---------------- song ----------------

YOUTUBE = re.compile(r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})")
SPOTIFY = re.compile(r"^/(?:intl-[a-z]{2}(?:-[a-z]{2})?/)?(track|album|playlist|episode)/([A-Za-z0-9]{22})/?$")
SOUNDCLOUD = re.compile(r"^/[A-Za-z0-9_-]+/(?:sets/)?[A-Za-z0-9_-]+/?$")
PLATFORMS = "YouTube, Spotify o SoundCloud"


def ParseSong(link: str) -> dict:
    """A song's link -> {platform, id, url, embed}. Raises ProfileError if it's not one we can play."""
    Link = (link or "").strip()
    if len(Link) > 300 or not Link:
        raise ProfileError(f"Pega el enlace de una canción de {PLATFORMS}.")
    if not re.match(r"https?://", Link):
        Link = "https://" + Link
    Url = urlparse(Link)
    Host = (Url.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    if Host in ("youtube.com", "music.youtube.com", "youtu.be", "youtube-nocookie.com"):
        M = YOUTUBE.search(Link)
        Id = M.group(1) if M else (parse_qs(Url.query).get("v") or [None])[0]
        if not Id or not re.fullmatch(r"[A-Za-z0-9_-]{11}", Id):
            raise ProfileError("Ese enlace de YouTube no lleva a un vídeo.")
        return {"platform": "youtube", "id": Id, "url": f"https://www.youtube.com/watch?v={Id}",
                "embed": f"https://www.youtube-nocookie.com/embed/{Id}"}
    if Host == "open.spotify.com":
        M = SPOTIFY.match(Url.path)
        if not M:
            raise ProfileError("Ese enlace de Spotify no lleva a una canción, un álbum o una lista.")
        Kind, Id = M.groups()
        return {"platform": "spotify", "id": f"{Kind}/{Id}", "url": f"https://open.spotify.com/{Kind}/{Id}",
                "embed": f"https://open.spotify.com/embed/{Kind}/{Id}"}
    if Host == "soundcloud.com":
        if not SOUNDCLOUD.match(Url.path):
            raise ProfileError("Ese enlace de SoundCloud no lleva a una canción.")
        Path = Url.path.rstrip("/")
        Clean = f"https://soundcloud.com{Path}"
        return {"platform": "soundcloud", "id": Path.lstrip("/"), "url": Clean,
                "embed": f"https://w.soundcloud.com/player/?url={quote(Clean, safe='')}&color=%23c41e28&auto_play=false&visual=false&show_comments=false"}
    if Host in ("on.soundcloud.com", "spotify.link"):
        raise ProfileError("Ese es un enlace corto: ábrelo y copia el enlace completo de la canción.")
    raise ProfileError(f"Solo se pueden poner canciones de {PLATFORMS}.")


OEMBED = {
    "youtube": "https://www.youtube.com/oembed",
    "spotify": "https://open.spotify.com/oembed",
    "soundcloud": "https://soundcloud.com/oembed",
}


async def SongTitle(song: dict) -> str | None:
    """The song's name from the platform's oEmbed (no key needed). None if it fails."""
    import aiohttp

    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=6)) as S:
            async with S.get(OEMBED[song["platform"]], params={"url": song["url"], "format": "json"}) as r:
                if r.status == 200:
                    D = await r.json(content_type=None)
                    Title, Author = str(D.get("title") or "").strip(), str(D.get("author_name") or "").strip()
                    if Title and Author and Author.lower() not in Title.lower() and song["platform"] != "soundcloud":
                        Title = f"{Title} · {Author}"
                    return Title[:120] or None
    except Exception:
        return None
    return None


def PublicSong(song: dict | None) -> dict | None:
    if not song or not song.get("embed"):
        return None
    return {K: song.get(K) for K in ("platform", "url", "embed", "title")}


class Songs:
    """Putting a song on your profile (charged) and taking it off."""

    def __init__(self, db, economy, title=SongTitle):
        self.col = db[CARDS]
        self.eco = economy
        self.title = title

    async def Get(self, guild_id: int, user_id: int) -> dict | None:
        D = await self.col.find_one({"_id": Key(guild_id, user_id)}, {"song": 1}) or {}
        return PublicSong(D.get("song"))

    async def Set(self, guild_id: int, user_id: int, link: str) -> dict:
        Song = ParseSong(link)
        Current = await self.col.find_one({"_id": Key(guild_id, user_id)}, {"song": 1}) or {}
        if (Current.get("song") or {}).get("url") == Song["url"]:
            raise ProfileError("Esa ya es tu canción.")
        Song["title"] = await self.title(Song)
        if Song["platform"] == "soundcloud" and not Song["title"]:
            raise ProfileError("No encuentro esa canción en SoundCloud. ¿Es pública?")
        async with self.eco.Lock(guild_id, user_id):
            try:
                Wallet = await J.Charge(self.eco, guild_id, user_id, SONG_PRICE, "Perfil: canción", ref=f"song:{Song['url']}"[:200])
            except InsufficientFunds as e:
                raise ProfileError(J.Short(SONG_PRICE, e), 402)
            Song["at"] = Now()
            await self.col.update_one({"_id": Key(guild_id, user_id)},
                                      {"$set": {"song": Song, "guild_id": guild_id, "user_id": user_id}}, upsert=True)
        return {"song": PublicSong(Song), **Wallet}

    async def Remove(self, guild_id: int, user_id: int) -> bool:
        R = await self.col.update_one({"_id": Key(guild_id, user_id), "song": {"$exists": True}}, {"$unset": {"song": ""}})
        return bool(R.modified_count)


# ---------------- status: where they are, when they were last seen ----------------

PLACES = {
    "plaza": "En la Plaza",
    "te": "En la Casa de té",
    "sacos": "Jugando a Atrapabolsas",
    "vias": "En las vías del Sótano",
    "ramen": "En el puesto de ramen",
    "pesca": "Pescando en la Plaza",
    "casa": "En la Ciudad del Sótano",
    "casino": "En el casino",
}
# where a link takes you to join them
GO = {"plaza": "/plaza", "te": "/plaza/te", "sacos": "/plaza/te", "vias": "/plaza", "ramen": "/plaza",
      "pesca": "/plaza", "casa": "/ciudad", "casino": "/casino"}


class Seen:
    def __init__(self, db, clock=time.monotonic):
        self.col = db[SEEN]
        self.cards = db[CARDS]
        self.clock = clock
        self.last: dict[tuple, float] = {}

    async def Touch(self, guild_id: int, user_id: int, source: str = "web"):
        """They did something (on the website or in Discord): at most once a minute."""
        K = (guild_id, user_id, source)
        T = self.clock()
        if T - self.last.get(K, -1e9) < TOUCH_EVERY:
            return
        self.last[K] = T
        if len(self.last) > 20000:
            self.last.clear()
        At = Now()
        await self.col.update_one({"_id": Key(guild_id, user_id)},
                                  {"$set": {"at": At, f"{source}_at": At, "guild_id": guild_id, "user_id": user_id}}, upsert=True)

    async def Where(self, guild_id: int, user_id: int, where: str | None):
        """The page they have open says where they are (every minute or so while it's open); None: they left."""
        At = Now()
        if where is None:
            await self.col.update_one({"_id": Key(guild_id, user_id)}, {"$unset": {"where": "", "where_at": ""}})
            return
        if where not in PLACES:
            raise ProfileError("Ese sitio no existe.")
        self.last[(guild_id, user_id, "web")] = self.clock()
        await self.col.update_one({"_id": Key(guild_id, user_id)},
                                  {"$set": {"where": where, "where_at": At, "at": At, "web_at": At,
                                            "guild_id": guild_id, "user_id": user_id}}, upsert=True)

    async def Hidden(self, guild_id: int, user_id: int) -> bool:
        D = await self.cards.find_one({"_id": Key(guild_id, user_id)}, {"hide_status": 1}) or {}
        return bool(D.get("hide_status"))

    async def Hide(self, guild_id: int, user_id: int, hide: bool) -> bool:
        await self.cards.update_one({"_id": Key(guild_id, user_id)},
                                    {"$set": {"hide_status": bool(hide), "guild_id": guild_id, "user_id": user_id}}, upsert=True)
        return bool(hide)

    async def Status(self, guild_id: int, user_id: int, mine: bool = False) -> dict:
        """{hidden, now, where, go, seen}: now is a sentence ("En la Plaza") while they're there; seen is ISO time."""
        Hidden = await self.Hidden(guild_id, user_id)
        if Hidden and not mine:
            return {"hidden": True, "now": None, "where": None, "go": None, "seen": None}
        D = await self.col.find_one({"_id": Key(guild_id, user_id)}) or {}
        Where, WhereAt, At = D.get("where"), Aware(D.get("where_at")), Aware(D.get("at"))
        Live = Where in PLACES and WhereAt and Now() - WhereAt < NOW_FOR
        return {
            "hidden": Hidden,
            "now": PLACES[Where] if Live else None,
            "where": Where if Live else None,
            "go": GO.get(Where) if Live else None,
            "seen": At.isoformat() if At else None,
        }


_SEEN: dict[int, Seen] = {}


def SeenFor(db) -> Seen:
    """One per database, so Discord and the website share the once-a-minute limit."""
    if id(db) not in _SEEN:
        _SEEN[id(db)] = Seen(db)
    return _SEEN[id(db)]
