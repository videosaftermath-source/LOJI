"""
Companions ("compañeros", collection "city_companions", one document per member): little pets that only look nice.
They walk behind your avatar in the Plaza and around your house; they give no perks (the economy pets of /mascota
are something else).

Every one costs PRICE coins. Some are only for boosters or for VIP (any paid tier): you need that to buy them and to
take them out; if you stop being one, you keep them, and they come back out when you are again.

Art: tools/companions.py → web/public/pets/ (sheet.png, atlas.json).
"""

from core.city import rules as R
from core.city import wallet as J
from core.economy.service import InsufficientFunds

COLLECTION = "city_companions"
PRICE = 4000
GROUPS = {"todos": "Para todos", "booster": "Boosters", "vip": "VIP"}

# id, name, group
CATALOG = [
    ("perrito", "Perrito del lazo", "todos"), ("koala", "Koala", "todos"), ("gato-naranja", "Gato atigrado", "todos"),
    ("oso-miel", "Osito de miel", "todos"), ("zorro-panuelo", "Zorro del pañuelo", "todos"),
    ("conejo-blanco", "Conejo de nieve", "todos"), ("shiba", "Shiba", "todos"),
    ("hamster-bellota", "Hámster bellotero", "todos"), ("hamster-rojo", "Hámster pelirrojo", "todos"),
    ("gato-azul", "Gato celeste", "todos"),
    ("dino", "Dino", "booster"), ("ajolote", "Ajolote", "booster"), ("gata-luna", "Gata lunar", "booster"),
    ("zorro-fresa", "Zorro de fresa", "booster"), ("hamster-bollo", "Hámster bollo", "booster"),
    ("gato-pudding", "Gato pudín", "vip"), ("gato-cupcake", "Gato rollito", "vip"),
    ("conejo-macaron", "Conejo macaron", "vip"), ("erizo-tarta", "Erizo de tarta", "vip"),
    ("oso-chocolate", "Oso de chocolate", "vip"), ("gata-rosa", "Gata rosa", "vip"),
    ("conejita-rosa", "Conejita del lazo", "vip"), ("zorrita-flores", "Zorrita de flores", "vip"),
]
BY_ID = {Id: {"id": Id, "name": Name, "group": Group} for Id, Name, Group in CATALOG}
NEEDS = {"booster": "Solo para boosters del servidor.", "vip": "Solo para miembros VIP."}


def Allowed(group: str, booster: bool, vip: bool) -> bool:
    return group == "todos" or (group == "booster" and booster) or (group == "vip" and vip)


class Companions:
    def __init__(self, db, economy):
        """economy: core.economy.service.EconomyService."""
        self.col = db[COLLECTION]
        self.eco = economy

    async def Setup(self):
        await self.col.create_index([("guild_id", 1), ("user_id", 1)])

    def Key(self, guild_id: int, user_id: int) -> str:
        return f"{guild_id}:{user_id}"

    async def Get(self, guild_id: int, user_id: int) -> dict:
        return await self.col.find_one({"_id": self.Key(guild_id, user_id)}) or {"owned": [], "active": None}

    async def Buy(self, guild_id: int, user_id: int, pet: str, booster: bool, vip: bool) -> dict:
        Info = BY_ID.get(pet)
        if not Info:
            raise R.CityError("Esa mascota no existe.", 404)
        if not Allowed(Info["group"], booster, vip):
            raise R.CityError(NEEDS[Info["group"]], 403)
        async with self.eco.Lock(guild_id, user_id):
            if pet in (await self.Get(guild_id, user_id)).get("owned", []):
                raise R.CityError("Ya tienes esa mascota.", 400)
            try:
                Wallets = await J.Charge(self.eco, guild_id, user_id, PRICE, f"Ciudad: mascota {Info['name']}", ref=f"pet:{pet}")
            except InsufficientFunds as e:
                raise R.CityError(J.Short(PRICE, e), 402)
            # the first one comes straight out with you
            Doc = await self.Get(guild_id, user_id)
            Set = {"guild_id": guild_id, "user_id": user_id}
            if not Doc.get("active"):
                Set["active"] = pet
            await self.col.update_one({"_id": self.Key(guild_id, user_id)},
                                      {"$addToSet": {"owned": pet}, "$set": Set, "$push": {"log": {"pet": pet, "at": R.Now(), "paid": PRICE}}},
                                      upsert=True)
        return {"pet": pet, **Wallets}

    async def Use(self, guild_id: int, user_id: int, pet: str | None, booster: bool, vip: bool) -> str | None:
        """Takes a pet out with you (None: none)."""
        if pet is not None:
            Info = BY_ID.get(pet)
            if not Info or pet not in (await self.Get(guild_id, user_id)).get("owned", []):
                raise R.CityError("Esa mascota no es tuya.", 404)
            if not Allowed(Info["group"], booster, vip):
                raise R.CityError(NEEDS[Info["group"]], 403)
        await self.col.update_one({"_id": self.Key(guild_id, user_id)},
                                  {"$set": {"active": pet, "guild_id": guild_id, "user_id": user_id}}, upsert=True)
        return pet

    async def Out(self, guild_id: int, user_id: int, booster: bool, vip: bool) -> str | None:
        """The pet walking with someone right now (None if theirs is only for boosters or VIP and they aren't)."""
        Pet = (await self.Get(guild_id, user_id)).get("active")
        return Pet if Pet in BY_ID and Allowed(BY_ID[Pet]["group"], booster, vip) else None

    async def Outs(self, guild_id: int, people: dict) -> dict:
        """{user id: pet} for several people. people: {user id: (booster, vip)}."""
        if not people:
            return {}
        Docs = await self.col.find({"_id": {"$in": [self.Key(guild_id, U) for U in people]}}).to_list(length=None)
        Out = {}
        for D in Docs:
            U, Pet = D.get("user_id"), D.get("active")
            if U in people and Pet in BY_ID and Allowed(BY_ID[Pet]["group"], *people[U]):
                Out[U] = Pet
        return Out

    def Public(self, doc: dict, booster: bool, vip: bool) -> dict:
        Owned = set(doc.get("owned") or [])
        return {
            "price": PRICE, "groups": GROUPS, "active": doc.get("active") if doc.get("active") in BY_ID else None,
            "list": [{**Info, "owned": Info["id"] in Owned, "allowed": Allowed(Info["group"], booster, vip)} for Info in BY_ID.values()],
        }
