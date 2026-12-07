"""
Visiting houses with your avatar, and the record player.

- Who is in a house: every visitor's page says "I'm here" every so often (collection city_presence, one document per
  member, so you are in one house at a time). Whoever hasn't said it for HERE_FOR seconds has left.
- Each house is open, for friends only, or closed (collection city_houses, one document per house; it goes back to
  open when the house changes hands). Whoever lives there can always come in, and can send a visitor away: they can't
  come back for an hour (city_bans).
- Friends belong to the person, not to the house (city_friends).
- The record player: up to PLAYLIST YouTube songs, saved on the house. It only plays if the house has one placed.
"""

import re
from datetime import timedelta

from core.city import rules as R

PRESENCE, HOUSES, BANS, FRIENDS = "city_presence", "city_houses", "city_bans", "city_friends"
HERE_FOR = 90  # seconds
BAN = timedelta(hours=1)
PLAYLIST = 10
FRIENDS_MAX = 100
PRIVACY = {"abierta": "Abierta", "amigos": "Solo amigos", "cerrada": "Cerrada"}
YOUTUBE = re.compile(r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/|live/)|youtu\.be/|music\.youtube\.com/watch\?(?:.*&)?v=)"
                     r"([A-Za-z0-9_-]{11})")


def VideoId(link: str) -> str | None:
    """The id of a YouTube video from its link (or the id itself)."""
    link = (link or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", link):
        return link
    M = YOUTUBE.search(link)
    return M.group(1) if M else None


class Visits:
    def __init__(self, db):
        self.db = db
        self.presence = db[PRESENCE]
        self.houses = db[HOUSES]
        self.bans = db[BANS]
        self.friends = db[FRIENDS]

    async def Setup(self):
        await self.presence.create_index([("guild_id", 1), ("home", 1)])

    # ---------------- the house's rules ----------------
    async def House(self, guild_id: int, home: str, owner: int | None) -> dict:
        """{privacy, playlist} of the house, as the one who lives there now left them."""
        Doc = await self.houses.find_one({"_id": f"{guild_id}:{home}"})
        if not Doc or Doc.get("owner") != owner:
            return {"privacy": "abierta", "playlist": []}
        return {"privacy": Doc.get("privacy") or "abierta", "playlist": list(Doc.get("playlist") or [])}

    async def _Save(self, guild_id: int, home: str, owner: int, change: dict):
        Doc = await self.houses.find_one({"_id": f"{guild_id}:{home}"})
        if Doc and Doc.get("owner") != owner:  # a new resident starts from scratch
            await self.houses.delete_one({"_id": Doc["_id"]})
        await self.houses.update_one({"_id": f"{guild_id}:{home}"},
                                     {"$set": {"guild_id": guild_id, "home": home, "owner": owner, **change}}, upsert=True)

    async def SetPrivacy(self, guild_id: int, home: str, owner: int, privacy: str) -> dict:
        if privacy not in PRIVACY:
            raise R.CityError("Elige abierta, solo amigos o cerrada.", 400)
        await self._Save(guild_id, home, owner, {"privacy": privacy})
        if privacy != "abierta":  # whoever can't be here anymore leaves
            Allowed = set(await self.Friends(guild_id, owner)) if privacy == "amigos" else set()
            Here = await self.Visitors(guild_id, home)
            Out = [U for U in Here if U != owner and U not in Allowed]
            if Out:
                await self.presence.delete_many({"_id": {"$in": [f"{guild_id}:{U}" for U in Out]}, "home": home})
        return {"privacy": privacy}

    async def SetPlaylist(self, guild_id: int, home: str, owner: int, links, titles=None) -> dict:
        if not isinstance(links, list):
            raise R.CityError("Manda una lista de enlaces.", 400)
        Ids = []
        for L in links:
            if not str(L or "").strip():
                continue
            I = VideoId(str(L))
            if not I:
                raise R.CityError(f"Eso no es un enlace de YouTube: {str(L)[:60]}", 400)
            if I not in Ids:
                Ids.append(I)
        if len(Ids) > PLAYLIST:
            raise R.CityError(f"Caben {PLAYLIST} canciones como mucho.", 400)
        Old = {S["id"]: S["title"] for S in (await self.House(guild_id, home, owner))["playlist"]}
        New = [I for I in Ids if I not in Old]
        Found = (await titles(New)) if titles and New else {}
        Songs = [{"id": I, "title": Old.get(I) or Found.get(I) or "Canción de YouTube"} for I in Ids]
        await self._Save(guild_id, home, owner, {"playlist": Songs})
        return {"playlist": Songs}

    # ---------------- friends ----------------
    async def Friends(self, guild_id: int, user_id: int) -> list[int]:
        Doc = await self.friends.find_one({"_id": f"{guild_id}:{user_id}"})
        return [int(F) for F in (Doc or {}).get("friends") or []]

    async def SetFriend(self, guild_id: int, user_id: int, friend: int, on: bool) -> dict:
        if friend == user_id:
            raise R.CityError("Ya eres tu propio amigo.", 400)
        if on:
            if len(await self.Friends(guild_id, user_id)) >= FRIENDS_MAX:
                raise R.CityError(f"Caben {FRIENDS_MAX} amigos como mucho.", 400)
            await self.friends.update_one({"_id": f"{guild_id}:{user_id}"}, {"$addToSet": {"friends": friend}}, upsert=True)
        else:
            await self.friends.update_one({"_id": f"{guild_id}:{user_id}"}, {"$pull": {"friends": friend}})
        return {"friends": [str(F) for F in await self.Friends(guild_id, user_id)]}

    # ---------------- who can come in ----------------
    async def Enter(self, guild_id: int, home: str, owner: int | None, user_id: int):
        """Raises 403 if the member can't come in."""
        if owner is None or user_id == owner:
            return
        Ban = await self.bans.find_one({"_id": f"{guild_id}:{home}:{user_id}"})
        if Ban and R.Aware(Ban["until"]) > R.Now():
            Left = max(1, int((R.Aware(Ban["until"]) - R.Now()).total_seconds() // 60) + 1)
            raise R.CityError(f"Te echaron de esta casa: podrás volver en {Left} min.", 403)
        Privacy = (await self.House(guild_id, home, owner))["privacy"]
        if Privacy == "cerrada":
            raise R.CityError("Esta casa está cerrada: no se puede visitar.", 403)
        if Privacy == "amigos" and user_id not in await self.Friends(guild_id, owner):
            raise R.CityError("En esta casa solo entran los amigos de quien vive aquí.", 403)

    async def Here(self, guild_id: int, home: str, user_id: int):
        await self.presence.update_one({"_id": f"{guild_id}:{user_id}"},
                                       {"$set": {"guild_id": guild_id, "user_id": user_id, "home": home, "at": R.Now()}},
                                       upsert=True)

    async def Leave(self, guild_id: int, home: str, user_id: int):
        await self.presence.delete_one({"_id": f"{guild_id}:{user_id}", "home": home})

    async def Visitors(self, guild_id: int, home: str) -> list[int]:
        Since = R.Now() - timedelta(seconds=HERE_FOR)
        Docs = await self.presence.find({"guild_id": guild_id, "home": home, "at": {"$gte": Since}}).to_list(length=None)
        return [D["user_id"] for D in sorted(Docs, key=lambda D: R.Aware(D["at"]))]

    async def Kick(self, guild_id: int, home: str, owner: int, user_id: int) -> dict:
        if user_id == owner:
            raise R.CityError("No puedes echarte de tu propia casa.", 400)
        await self.bans.update_one({"_id": f"{guild_id}:{home}:{user_id}"},
                                   {"$set": {"guild_id": guild_id, "home": home, "user_id": user_id, "until": R.Now() + BAN}},
                                   upsert=True)
        await self.Leave(guild_id, home, user_id)
        return {"kicked": str(user_id)}
