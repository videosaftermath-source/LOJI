"""
Everyone's avatar: how it looks and the clothes they own (collection city_avatars, one document per member).

- Someone new gets a random free look (core.city.avatar.Starter) with its basic clothes.
- Body, skin, eyes, hairstyle and hair color are free to change.
- Clothes are bought once and kept: shoes 500, the rest 1.000-5.000, the luxury outfits 10.000.
  The Vibe line is for boosters: only they buy it or wear it (if the boost ends, LOJI puts the basics back on).
- Some members have options of their own (core.city.avatar.EXCLUSIVE): a body, a hairstyle, a hair colour and clothes
  that nobody else sees in the editor or can put on. Their clothes are given to them, never sold or sold back.
"""

from core.city import avatar as AV
from core.city import rules as R
from core.city import wallet as J
from core.economy.service import InsufficientFunds

AVATARS = "city_avatars"


def Public(doc: dict) -> dict:
    return {"look": doc["look"], "owned": list(doc.get("owned") or [])}


class Wardrobe:
    def __init__(self, db, economy):
        self.db = db
        self.eco = economy
        self.col = db[AVATARS]

    async def Setup(self):
        await self.col.create_index([("guild_id", 1), ("user_id", 1)])

    def Key(self, guild_id: int, user_id: int) -> str:
        return f"{guild_id}:{user_id}"

    async def Get(self, guild_id: int, user_id: int, booster: bool = False) -> dict:
        """The member's avatar, made the first time it's asked for."""
        Doc = await self.col.find_one({"_id": self.Key(guild_id, user_id)})
        if not Doc:
            Look = AV.Starter()
            Doc = {"_id": self.Key(guild_id, user_id), "guild_id": guild_id, "user_id": user_id, "look": Look,
                   "owned": [Look["top"], Look["bottom"], Look["shoes"]], "created_at": R.Now()}
            try:
                await self.col.insert_one(Doc)
            except Exception:  # made at the same time by another request
                Doc = await self.col.find_one({"_id": self.Key(guild_id, user_id)})
        Mine = AV.Allowed(user_id, "items") - set(Doc.get("owned") or [])
        if Mine:  # the clothes made for them: theirs from the start
            await self.col.update_one({"_id": Doc["_id"]}, {"$addToSet": {"owned": {"$each": sorted(Mine)}}})
            Doc["owned"] = list(Doc.get("owned") or []) + sorted(Mine)
        if not booster and any(AV.ITEMS.get(Doc["look"].get(S) or "", ("",) * 4)[3] == "vibe" for S in AV.SLOTS):
            Doc["look"] = self.Basics(Doc)
            await self.col.update_one({"_id": Doc["_id"]}, {"$set": {"look": Doc["look"]}})
        return Doc

    def Basics(self, doc: dict) -> dict:
        """The look with the boosters' clothes swapped for basics the member owns."""
        Look = dict(doc["look"])
        Owned = list(doc.get("owned") or [])
        for S in ("top", "bottom", "shoes"):
            if not Look.get(S) or AV.ITEMS[Look[S]][3] == "vibe":
                Look[S] = next((I for I in Owned if AV.ITEMS.get(I, ("", ""))[1] == S and AV.ITEMS[I][3] != "vibe"), None) \
                    or {"top": "camiseta-basica-gris", "bottom": "pantalon-basico-azul", "shoes": "zapatillas-basicas"}[S]
        if Look.get("outfit") and AV.ITEMS[Look["outfit"]][3] == "vibe":
            Look["outfit"] = None
        return Look

    async def SetShown(self, guild_id: int, user_id: int, on: bool) -> bool:
        """Whether the avatar (and its pet) shows on the member's profile, on the website and in /perfil."""
        await self.Get(guild_id, user_id)
        await self.col.update_one({"_id": self.Key(guild_id, user_id)}, {"$set": {"profile": bool(on)}})
        return bool(on)

    async def Looks(self, guild_id: int, user_ids) -> dict:
        """{user_id: look} of those who have an avatar."""
        Ids = [self.Key(guild_id, int(U)) for U in user_ids if U]
        Docs = await self.col.find({"_id": {"$in": Ids}}).to_list(length=None) if Ids else []
        return {D["user_id"]: D["look"] for D in Docs}

    async def SetLook(self, guild_id: int, user_id: int, body: dict, booster: bool) -> dict:
        Doc = await self.Get(guild_id, user_id, booster)
        Owned = set(Doc.get("owned") or [])
        Look = dict(Doc["look"])
        Free = {"body": AV.BODIES, "skin": AV.SKINS, "eyes": AV.EYES, "hair": AV.HAIR, "hair_color": AV.HAIR_COLORS}
        for K, Options in Free.items():
            if K in body:
                Kind = {"body": "bodies", "hair": "hair", "hair_color": "hair_colors"}.get(K)
                if body[K] not in Options or Kind and body[K] in AV.EXCLUSIVE_OPTIONS[Kind] and body[K] not in AV.Allowed(user_id, Kind):
                    raise R.CityError("Esa opción no existe.", 400)
                Look[K] = body[K]
        for S in AV.SLOTS:
            if S not in body:
                continue
            Item = body[S] or None
            if Item is None:
                if S not in ("outfit", "head", "face"):
                    raise R.CityError("No puedes salir sin ropa.", 400)
                Look[S] = None
                continue
            if Item not in AV.ITEMS or AV.ITEMS[Item][1] != S:
                raise R.CityError("Esa prenda no va ahí.", 400)
            if Item not in Owned or AV.ITEMS[Item][3] == "exclusivo" and Item not in AV.Allowed(user_id, "items"):
                raise R.CityError("Esa prenda no es tuya: cómprala primero.", 403)
            if AV.ITEMS[Item][3] == "vibe" and not booster:
                raise R.CityError("La línea Vibe es solo para boosters.", 403)
            Look[S] = Item
        if "outfit" not in body and any(S in body for S in ("top", "bottom", "shoes")):
            Look["outfit"] = None  # dressing piece by piece takes the outfit off
        await self.col.update_one({"_id": Doc["_id"]}, {"$set": {"look": Look}})
        return {"look": Look}

    async def Buy(self, guild_id: int, user_id: int, item: str, booster: bool) -> dict:
        if item not in AV.ITEMS or AV.ITEMS[item][3] in ("inicial", "exclusivo"):
            raise R.CityError("Esa prenda no está a la venta.", 404)
        Name, Slot, Price, Line = AV.ITEMS[item][:4]
        if Line == "vibe" and not booster:
            raise R.CityError("La línea Vibe es solo para boosters.", 403)
        Doc = await self.Get(guild_id, user_id, booster)
        async with self.eco.Lock(guild_id, user_id):
            if await self.col.count_documents({"_id": Doc["_id"], "owned": item}):
                raise R.CityError("Ya la tienes.", 409)
            try:
                Wallets = await J.Charge(self.eco, guild_id, user_id, Price, f"Ciudad: {Name}", ref=item)
            except InsufficientFunds as e:
                raise R.CityError(J.Short(Price, e), 402)
            await self.col.update_one({"_id": Doc["_id"]}, {"$addToSet": {"owned": item}})
        return {"item": item, **Wallets}


    async def Sell(self, guild_id: int, user_id: int, item: str) -> dict:
        """Sells a garment back to LOJI (R.SellBack of its price). Not the free basics, not what you're wearing."""
        if item not in AV.ITEMS or AV.ITEMS[item][3] in ("inicial", "exclusivo"):
            raise R.CityError("Esa prenda no se puede vender.", 400)
        Key = self.Key(guild_id, user_id)
        async with self.eco.Lock(guild_id, user_id):
            Doc = await self.col.find_one({"_id": Key})
            if not Doc or item not in (Doc.get("owned") or []):
                raise R.CityError("Esa prenda no es tuya.", 404)
            if item in (Doc.get("look") or {}).values():
                raise R.CityError("Quítatela antes de venderla.", 409)
            Done = await self.col.update_one({"_id": Key, "owned": item, "look.%s" % AV.ITEMS[item][1]: {"$ne": item}}, {"$pull": {"owned": item}})
            if not Done.modified_count:
                raise R.CityError("Esa prenda no es tuya.", 404)
            Gets, Tax = R.SellBack(AV.ITEMS[item][2])
            Wallets = await J.Give(self.eco, guild_id, user_id, Gets, f"Ciudad: vendiste {AV.ITEMS[item][0]}", ref=item)
        return {"item": item, "paid": Gets, "tax": Tax, **Wallets}


def Catalog(user_id: int = 0) -> list[dict]:
    """What the shop lists: everything on sale, and for whoever has them, their own exclusive pieces."""
    Mine = AV.Allowed(user_id, "items")
    return [{"id": I, "name": V[0], "slot": V[1], "price": V[2], "line": V[3]} for I, V in AV.ITEMS.items()
            if V[3] != "inicial" and (V[3] != "exclusivo" or I in Mine)]


def Options(user_id: int = 0) -> dict:
    """The editor's choices: the exclusive ones only for whoever has them."""
    See = lambda kind, K: K not in AV.EXCLUSIVE_OPTIONS[kind] or K in AV.Allowed(user_id, kind)
    return {"bodies": {K: V for K, V in AV.BODIES.items() if See("bodies", K)},
            "skins": {K: {"name": V[0], "color": "#%02x%02x%02x" % V[1]} for K, V in AV.SKINS.items()},
            "eyes": {K: "#%02x%02x%02x" % V for K, V in AV.EYES.items()},
            "hair": {K: V[0] for K, V in AV.HAIR.items() if See("hair", K)},
            "hair_colors": {K: "#%02x%02x%02x" % V for K, V in AV.HAIR_COLORS.items() if See("hair_colors", K)},
            "lines": {K: V for K, V in AV.LINES.items() if K != "exclusivo" or AV.Allowed(user_id, "items")}}
