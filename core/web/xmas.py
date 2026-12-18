"""
El Arbolito on the website (see core/xmas.py for the rules and the season).

  GET  /api/arbolito                  -> season, options, your tree, the gifts under it, the ones you left, the top trees
  GET  /api/arbolito/miembros?q=      -> the server's members grouped by their shown role, like Discord's list
  GET  /api/arbolito/arbol/{id}       -> someone's tree and the (closed) gifts under it
  POST /api/arbolito/arbol            -> {color, topper, lights, balls}: create or change your tree
  POST /api/arbolito/regalo           -> {to, shape, wrap, color, message, song, coins, anonymous}: leave a gift
  POST /api/arbolito/regalo/{id}/abrir   -> open a gift under your tree (from the 25th)
  POST /api/arbolito/regalo/{id}/retirar -> take back a gift you left (before it's opened): the coins come back
"""

import logging
import secrets
from datetime import datetime, timedelta, timezone

from pymongo.errors import DuplicateKeyError

from core import xmas as X
from core.economy.constants import TRANSFER
from core.economy.service import InsufficientFunds
from core.profile_extras import ParseSong, ProfileError, PublicSong, SongTitle

logger = logging.getLogger(__name__)

GROUP_MAX = 80  # members shown per role (the search finds the rest)
NOTE_EVERY = timedelta(hours=8)  # at most one "you have a gift" DM per person in this time


def Now() -> datetime:
    return datetime.now(timezone.utc)


def Coins(n: int) -> str:
    return f"{int(n):,}".replace(",", ".")


class WebXmas:
    def __init__(self, db, guild, economy, offset, dm=None, now=Now, title=SongTitle, url=""):
        """guild() -> the server; offset() -> its UTC offset in hours; dm(member, text) -> sends a DM (may fail)."""
        self.db, self.guild, self.eco, self.offset, self.dm = db, guild, economy, offset, dm
        self.now, self.title, self.url = now, title, url.rstrip("/")
        self.trees, self.gifts, self.notes = db[X.TREES], db[X.GIFTS], db["xmas_notes"]

    async def Setup(self):
        await self.gifts.create_index([("guild_id", 1), ("year", 1), ("to", 1)])
        await self.gifts.create_index([("guild_id", 1), ("year", 1), ("from", 1)])
        await self.gifts.create_index("id", unique=True)

    async def Season(self) -> dict:
        return X.Season(self.now(), await self.offset())

    async def Access(self) -> bool:
        return (await self.Season())["open"]

    async def Need(self) -> dict:
        S = await self.Season()
        if not S["open"]:
            raise X.XmasError("El Arbolito vuelve en diciembre.", 404)
        return S

    # ---------------- people ----------------

    def Person(self, member) -> dict:
        Avatar = getattr(getattr(member, "display_avatar", None), "replace", None)
        return {"id": str(member.id), "name": member.display_name,
                "avatar": Avatar(size=64).url if Avatar else None}

    def Who(self, user_id) -> dict:
        M = self.guild().get_member(int(user_id)) if user_id else None
        return self.Person(M) if M else {"id": str(user_id), "name": "Alguien que ya no está", "avatar": None}

    def Key(self, year: int, user_id: int) -> str:
        return f"{self.guild().id}:{year}:{user_id}"

    async def TreeOf(self, year: int, user_id: int) -> dict | None:
        D = await self.trees.find_one({"_id": self.Key(year, user_id)})
        return {K: D[K] for K in ("color", "topper", "lights", "balls")} if D else None

    def Box(self, gift: dict, viewer: int) -> dict:
        """A gift as anyone sees it under a tree: the box and who left it (not what's inside)."""
        Out = {"id": gift["id"], "box": gift["box"], "opened": gift["status"] == "opened",
               "from": None if gift.get("anonymous") else self.Who(gift["from"]), "mine": gift["from"] == viewer}
        if gift["from"] == viewer:
            Out["anonymous"] = bool(gift.get("anonymous"))
        return Out

    def Inside(self, gift: dict) -> dict:
        """What's inside: only for the person it's for (once opened) and the one who left it."""
        return {"message": gift.get("message") or "", "song": PublicSong(gift.get("song")), "coins": gift.get("coins") or 0}

    async def Counts(self, year: int) -> dict[int, int]:
        Out: dict[int, int] = {}
        for G in await self.gifts.find({"guild_id": self.guild().id, "year": year}, {"to": 1}).to_list(length=None):
            Out[G["to"]] = Out.get(G["to"], 0) + 1
        return Out

    # ---------------- reading ----------------

    async def Overview(self, member) -> dict:
        S = await self.Need()
        Y, G = S["year"], self.guild()
        Mine = await self.gifts.find({"guild_id": G.id, "year": Y, "to": member.id}).sort("at", 1).to_list(length=None)
        Sent = await self.gifts.find({"guild_id": G.id, "year": Y, "from": member.id}).sort("at", -1).to_list(length=None)
        Counts = await self.Counts(Y)
        Top = sorted(Counts.items(), key=lambda P: -P[1])[:5]
        return {
            "season": S, "options": X.Options(), "tree": await self.TreeOf(Y, member.id), "me": self.Person(member),
            "gifts": [{**self.Box(D, member.id), **({"inside": self.Inside(D), "opened_at": D["opened_at"].isoformat()}
                                                    if D["status"] == "opened" else {})} for D in Mine],
            "sent": [{"id": D["id"], "to": self.Who(D["to"]), "box": D["box"], "opened": D["status"] == "opened",
                      "anonymous": bool(D.get("anonymous")), **self.Inside(D)} for D in Sent],
            "top": [{**self.Who(U), "gifts": N} for U, N in Top if G.get_member(U)],
            "stats": {"trees": await self.trees.count_documents({"guild_id": G.id, "year": Y}), "gifts": sum(Counts.values())},
            "balance": await self.eco.Balance(G.id, member.id),
        }

    async def Members(self, member, query: str = "") -> dict:
        S = await self.Need()
        G = self.guild()
        Q = " ".join(str(query or "").lower().split())[:40]
        Trees = {D["user_id"] for D in await self.trees.find({"guild_id": G.id, "year": S["year"]}, {"user_id": 1}).to_list(length=None)}
        Counts = await self.Counts(S["year"])
        Given = {D["to"] for D in await self.gifts.find({"guild_id": G.id, "year": S["year"], "from": member.id}, {"to": 1}).to_list(length=None)}
        Members = G.members.values() if isinstance(G.members, dict) else G.members
        Groups: dict = {}
        for M in Members:
            if getattr(M, "bot", False):
                continue
            if Q and Q not in M.display_name.lower() and Q not in str(getattr(M, "name", "")).lower():
                continue
            Shown = [R for R in getattr(M, "roles", []) if getattr(R, "hoist", False)]
            Top = max(Shown, key=lambda R: R.position) if Shown else None
            Groups.setdefault(Top.id if Top else 0, (Top, []))[1].append(M)
        Out = []
        for Id, (Role, People) in sorted(Groups.items(), key=lambda P: -(P[1][0].position if P[1][0] else -1)):
            People.sort(key=lambda M: (-Counts.get(M.id, 0), M.display_name.lower()))
            Colour = getattr(getattr(Role, "colour", None), "value", 0) if Role else 0
            Out.append({"id": str(Id), "name": Role.name if Role else "Miembros", "color": f"#{Colour:06x}" if Colour else None,
                        "count": len(People),
                        "members": [{**self.Person(M), "tree": M.id in Trees, "gifts": Counts.get(M.id, 0), "given": M.id in Given,
                                     "me": M.id == member.id} for M in People[:GROUP_MAX]]})
        return {"groups": Out}

    async def Tree(self, member, user_id) -> dict:
        S = await self.Need()
        Owner = self.guild().get_member(int(user_id)) if str(user_id).isdigit() else None
        if not Owner or getattr(Owner, "bot", False):
            raise X.XmasError("No encuentro a esa persona en el servidor.", 404)
        Gifts = await self.gifts.find({"guild_id": self.guild().id, "year": S["year"], "to": Owner.id}).sort("at", 1).to_list(length=None)
        return {"user": self.Person(Owner), "tree": await self.TreeOf(S["year"], Owner.id), "me": Owner.id == member.id,
                "gifts": [self.Box(D, member.id) for D in Gifts], "given": any(D["from"] == member.id for D in Gifts)}

    async def Snapshot(self, user_id: int) -> dict:
        """What /arbol ver draws: someone's tree and the boxes under it (never what's inside)."""
        S = await self.Need()
        Gifts = await self.gifts.find({"guild_id": self.guild().id, "year": S["year"], "to": int(user_id)}).sort("at", 1).to_list(length=None)
        return {"season": S, "tree": await self.TreeOf(S["year"], int(user_id)),
                "gifts": [{"box": D["box"], "opened": D["status"] == "opened"} for D in Gifts]}

    # ---------------- your tree ----------------

    async def SaveTree(self, member, body: dict) -> dict:
        S = await self.Need()
        Tree = X.CheckTree(body)
        await self.trees.update_one({"_id": self.Key(S["year"], member.id)},
                                    {"$set": {**Tree, "guild_id": self.guild().id, "year": S["year"], "user_id": member.id, "changed_at": self.now()},
                                     "$setOnInsert": {"created_at": self.now()}}, upsert=True)
        return {"tree": Tree}

    # ---------------- gifts ----------------

    async def Give(self, member, body: dict) -> dict:
        S = await self.Need()
        if not S["can_give"]:
            raise X.XmasError("Ya no se pueden dejar regalos este año: ahora toca abrirlos.", 409)
        G = self.guild()
        To = G.get_member(int(body["to"])) if str(body.get("to") or "").isdigit() else None
        if not To or getattr(To, "bot", False):
            raise X.XmasError("Elige a quién va el regalo.")
        if To.id == member.id:
            raise X.XmasError("Los regalos son para los demás: a ti te los dejan ellos. 🎄")
        Box = X.CheckBox(body)
        Message = X.CleanMessage(body.get("message"))
        Coins_ = X.CheckCoins(body.get("coins"))
        Song = None
        if str(body.get("song") or "").strip():
            try:
                Song = ParseSong(str(body["song"]))
            except ProfileError as e:
                raise X.XmasError(str(e))
        if not (Message or Song or Coins_):
            raise X.XmasError("Pon algo dentro: un mensaje, una canción o monedas.")
        Key = f"{G.id}:{S['year']}:{member.id}:{To.id}"
        if await self.gifts.find_one({"_id": Key}, {"_id": 1}):
            raise X.XmasError(f"Ya le dejaste un regalo a {To.display_name}. Puedes retirarlo y dejar otro.", 409)
        if await self.gifts.count_documents({"guild_id": G.id, "year": S["year"], "from": member.id}) >= X.MAX_SENT:
            raise X.XmasError(f"Ya dejaste {X.MAX_SENT} regalos este año. ¡Qué generosidad!", 409)
        if Song:
            try:
                Song["title"] = await self.title(Song)
            except Exception:
                Song["title"] = None
        if Coins_:
            try:
                await self.eco.Remove(G.id, member.id, Coins_, f"Arbolito: regalo para {To.display_name}"[:100], kind=TRANSFER, ref=f"xmas:{Key}")
            except InsufficientFunds as e:
                raise X.XmasError(f"No te alcanza: quieres meter {Coins(Coins_)} y tienes {Coins(e.balance)}.")
        Gift = {"_id": Key, "id": secrets.token_hex(6), "guild_id": G.id, "year": S["year"], "from": member.id, "to": To.id,
                "box": Box, "message": Message, "song": Song, "coins": Coins_, "anonymous": bool(body.get("anonymous")),
                "status": "closed", "at": self.now()}
        try:
            await self.gifts.insert_one(Gift)
        except DuplicateKeyError:
            if Coins_:
                await self.eco.Add(G.id, member.id, Coins_, "Arbolito: reembolso", kind=TRANSFER, ref=f"xmas:{Key}")
            raise X.XmasError(f"Ya le dejaste un regalo a {To.display_name}.", 409)
        await self.Tell(To, S)
        Where = "Lo abrirá el 25 de diciembre." if S["phase"] == "gifting" else "Ya lo puede abrir."
        return {"ok": True, "message": f"🎁 Regalo dejado bajo el árbol de {To.display_name}. {Where}",
                "gift": self.Box(Gift, member.id), "balance": await self.eco.Balance(G.id, member.id)}

    async def Tell(self, person, season: dict):
        """A DM to say there's a gift waiting (not more than once every few hours)."""
        if not self.dm:
            return
        Key = self.Key(season["year"], person.id)
        Since = self.now() - NOTE_EVERY
        try:
            R = await self.notes.update_one({"_id": Key, "$or": [{"at": {"$lt": Since}}, {"at": {"$exists": False}}]},
                                            {"$set": {"at": self.now()}}, upsert=False)
            if not R.matched_count:
                await self.notes.insert_one({"_id": Key, "at": self.now()})
        except DuplicateKeyError:
            return  # told recently
        When = "Se abren el **25 de diciembre**." if season["phase"] == "gifting" else "¡Ya puedes abrirlos!"
        Link = f"\n{self.url}/arbolito" if self.url else ""
        try:
            await self.dm(person, f"🎁 **Alguien te ha dejado un regalo bajo tu árbol** en LOJI. {When}{Link}")
        except Exception:
            logger.debug("[Xmas] Could not DM about a gift", exc_info=True)

    async def Gift(self, gift_id: str) -> dict:
        S = await self.Need()
        D = await self.gifts.find_one({"id": str(gift_id).lower(), "guild_id": self.guild().id, "year": S["year"]})
        if not D:
            raise X.XmasError("No encuentro ese regalo.", 404)
        return D

    async def Open(self, member, gift_id: str) -> dict:
        S = await self.Need()
        D = await self.Gift(gift_id)
        if D["to"] != member.id:
            raise X.XmasError("Ese regalo no es para ti.", 403)
        if not S["can_open"]:
            raise X.XmasError("¡Todavía no! Los regalos se abren el 25 de diciembre. 🎄", 409)
        R = await self.gifts.update_one({"_id": D["_id"], "status": "closed"}, {"$set": {"status": "opened", "opened_at": self.now()}})
        if not R.modified_count:
            raise X.XmasError("Ese regalo ya está abierto.", 409)
        if D.get("coins"):
            await self.eco.Add(self.guild().id, member.id, int(D["coins"]), "Arbolito: regalo de Navidad", kind=TRANSFER, ref=f"xmas:{D['_id']}")
        return {"gift": self.Box({**D, "status": "opened"}, member.id), "inside": self.Inside(D),
                "balance": await self.eco.Balance(self.guild().id, member.id)}

    async def TakeBack(self, member, gift_id: str) -> dict:
        await self.Need()
        D = await self.Gift(gift_id)
        if D["from"] != member.id:
            raise X.XmasError("Solo quien dejó el regalo puede retirarlo.", 403)
        R = await self.gifts.delete_one({"_id": D["_id"], "status": "closed"})
        if not R.deleted_count:
            raise X.XmasError("Ya lo abrieron: no se puede retirar.", 409)
        if D.get("coins"):
            await self.eco.Add(self.guild().id, member.id, int(D["coins"]), "Arbolito: regalo retirado", kind=TRANSFER, ref=f"xmas:{D['_id']}")
        return {"ok": True, "message": "Regalo retirado. Las monedas han vuelto a tu cartera." if D.get("coins") else "Regalo retirado.",
                "balance": await self.eco.Balance(self.guild().id, member.id)}

    # ---------------- Christmas morning ----------------

    async def Morning(self) -> int:
        """On the 25th (from 9:00, server time): one DM to everyone with gifts waiting. Returns how many were told."""
        Offset = await self.offset()
        S = X.Season(self.now(), Offset)
        if S["phase"] != "christmas" or X.Local(self.now(), Offset).hour < 9 or not self.dm:
            return 0
        G = self.guild()
        Waiting: dict[int, int] = {}
        for D in await self.gifts.find({"guild_id": G.id, "year": S["year"], "status": "closed"}, {"to": 1}).to_list(length=None):
            Waiting[D["to"]] = Waiting.get(D["to"], 0) + 1
        Told = 0
        for User, N in Waiting.items():
            Key = f"{G.id}:{S['year']}:{User}:morning"
            try:
                await self.notes.insert_one({"_id": Key, "at": self.now()})
            except DuplicateKeyError:
                continue
            Person = G.get_member(User)
            if not Person:
                continue
            Link = f"\n{self.url}/arbolito" if self.url else ""
            try:
                await self.dm(Person, f"🎄 **¡Feliz Navidad!** Tienes **{N} regalo{'s' if N != 1 else ''}** esperándote bajo tu árbol en LOJI.{Link}")
                Told += 1
            except Exception:
                logger.debug("[Xmas] Could not DM on Christmas morning", exc_info=True)
        return Told
