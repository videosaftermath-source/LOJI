"""
Inside the houses: which room a home has, its level (1 to 3, bought with upgrades), the furniture people buy and
where it stands. A home is a plot id ("xicheng-12"), "palacio" (the Emperor's) or "consejo-1" to "consejo-5".

Furniture belongs to the person who bought it, not to the house: when someone loses or leaves a plot, everything in
it goes back to their storage. Every room starts empty.
"""

import uuid

from core.city import furniture as F
from core.city import plan as P
from core.city import rules as R
from core.city.service import Name
from core.city import wallet as J
from core.economy.service import InsufficientFunds

ITEMS = R.ITEMS
COUNCIL_SEATS = 5
SPECIAL = {"palacio": "Palacio Imperial", **{f"consejo-{i}": f"Residencia del Consejo {i}" for i in range(1, COUNCIL_SEATS + 1)}}
NEON = ("gulou", "sanlitun")  # boosters and paid VIP: the neon loft, without levels
FLATS = {"torres": "piso", "penthouses": "penthouse"}  # the apartments, without levels


def Kind(home: str, level: int = 1) -> str:
    """The room of a home."""
    if home == "palacio":
        return "palacio"
    if home.startswith("consejo-"):
        return "consejo"
    Plot = P.Plot(home)
    if Plot and Plot["barrio"] in NEON:
        return "neon"
    if Plot and Plot["barrio"] in FLATS:
        return FLATS[Plot["barrio"]]
    return F.LEVELS[max(1, min(3, int(level or 1))) - 1]


def UpgradePrice(settings: dict, barrio: str, level: int) -> int | None:
    """What going from `level` to the next one costs, or None at the top (or for homes without levels)."""
    S = R.Merge(settings)
    Mult = list(S["upgrade"])
    if barrio in NEON or barrio in FLATS or level >= 1 + len(Mult):
        return None
    return max(0, round(R.Price(S, barrio) * float(Mult[level - 1])))


def Paid(settings: dict, doc: dict) -> int:
    """What a plot and its house's level upgrades cost (selling it gives R.SellBack of this)."""
    Total = int(doc.get("price") or 0)
    for L in range(1, int(doc.get("level") or 1)):
        Total += int(UpgradePrice(settings, doc.get("barrio"), L) or 0)
    return Total


def Special(settings: dict, user_id: int) -> list[str]:
    """The houses that come with a title: the palace for the Emperor, a Council house for each seat. They don't count
    towards the plots someone may buy, so the Emperor can still have a house and a flat of their own."""
    S = R.Merge(settings)
    Out = ["palacio"] if S.get("emperor") and int(S["emperor"]) == user_id else []
    for i, Seat in enumerate(list(S.get("council") or [])[:COUNCIL_SEATS]):
        if Seat and int(Seat) == user_id:
            Out.append(f"consejo-{i + 1}")
    return Out


def Cells(item: str, x: int, y: int, rot) -> set:
    """What a piece takes: floor tiles (x, y), or wall slots ("x" | "y", n)."""
    w, d = F.CATALOG[item][3]
    if F.CATALOG[item][2] == "wall":
        return {(rot, x + i) for i in range(w)}
    w, d = F.Footprint(item, int(rot))
    return {(x + i, y + j) for i in range(w) for j in range(d)}


def Fits(kind: str, item: str, x: int, y: int, rot, others: list[dict]) -> str | None:
    """Why the piece can't stand there, or None. others: the pieces already in the room."""
    if item not in F.CATALOG:
        return "Ese mueble no existe."
    Room = F.ROOMS[kind]
    Layer = F.CATALOG[item][2]
    if Layer == "wall":
        if rot not in ("x", "y"):
            return "Los cuadros van en una pared."
        Length = Room["w"] if rot == "y" else Room["d"]
        w = F.CATALOG[item][3][0]
        if x < 0 or x + w > Length:
            return "No cabe en esa pared."
        if any(n in F.WindowTiles(kind)[rot] for _, n in Cells(item, x, y, rot)):
            return "Ahí hay una ventana."
    else:
        if rot not in (0, 1, 2, 3):
            return "Giro no válido."
        w, d = F.Footprint(item, rot)
        if x < 0 or y < 0 or x + w > Room["w"] or y + d > Room["d"]:
            return "No cabe ahí."
    Mine = Cells(item, x, y, rot)
    for O in others:
        if F.CATALOG.get(O["item"], (0, 0, None))[2] != Layer:
            continue  # rugs lie under furniture; walls are their own place
        if Mine & Cells(O["item"], O["x"], O["y"], O["rot"]):
            return "Choca con otro mueble."
    return None


# The Emperor's palace comes furnished: these pieces, placed like this, are given to whoever lives there (once), plus
# one of every other piece in their storage. They can move, turn and put away everything afterwards.
PALACE = [
    ("trono", 6, 0, 0), ("alfombra-imperial", 5, 4, 0),
    ("columna", 4, 3, 0), ("columna", 10, 3, 0), ("columna", 4, 8, 0), ("columna", 10, 8, 0),
    ("jarron", 4, 0, 0), ("jarron", 10, 0, 0), ("jarron-pequeno", 0, 12, 0), ("jarron-pequeno", 15, 12, 0),
    ("biombo", 0, 2, 1), ("biombo", 13, 0, 0), ("mesa-te", 1, 9, 0),
    ("farol", 3, 12, 0), ("farol", 12, 12, 0), ("farol", 15, 5, 0),
    ("bonsai", 0, 6, 0), ("bonsai", 13, 9, 0),
    ("pergamino", 7, 0, "y"), ("pergamino", 9, 0, "y"), ("pergamino", 2, 0, "x"), ("pergamino", 4, 0, "x"),
]


def Catalog() -> list[dict]:
    return [{"id": I, "name": F.CATALOG[I][0], "price": F.CATALOG[I][1], "kind": F.CATALOG[I][2],
             "w": F.CATALOG[I][3][0], "d": F.CATALOG[I][3][1], "group": G} for G, Ids in F.GROUPS for I in Ids]


def Public(doc: dict) -> dict:
    Rot = doc.get("rot")
    if isinstance(Rot, int):
        Rot %= 2  # pieces turned to show their back (an older version) face the viewer, on the same tiles
    return {"id": doc["_id"], "item": doc["item"], "x": doc.get("x"), "y": doc.get("y"), "rot": Rot,
            "picture": bool(doc.get("image")), "sell": R.SellBack(doc.get("price") or 0)[0]}


class Homes:
    def __init__(self, db, economy):
        self.db = db
        self.eco = economy
        self.plots = db[R.PLOTS]
        self.items = db[ITEMS]

    async def Setup(self):
        await self.items.create_index([("guild_id", 1), ("home", 1)])
        await self.items.create_index([("guild_id", 1), ("user_id", 1)])

    # ---------------- who lives where ----------------
    async def Owner(self, guild_id: int, home: str, settings: dict) -> tuple[int | None, dict | None]:
        """(the user who can decorate it, the plot doc). Raises 404 for homes that don't exist."""
        S = R.Merge(settings)
        if home == "palacio":
            return (int(S["emperor"]) if S.get("emperor") else None), None
        if home in SPECIAL:
            Seats = list(S.get("council") or [])
            i = int(home.split("-")[1]) - 1
            return (int(Seats[i]) if i < len(Seats) and Seats[i] else None), None
        if not P.Plot(home):
            raise R.CityError("Esa casa no existe.", 404)
        Doc = await self.plots.find_one({"_id": R.Key(guild_id, home)})
        if not Doc:
            raise R.CityError("Esa parcela está en venta: aún no vive nadie.", 404)
        return Doc["user_id"], Doc

    async def Settle(self, guild_id: int, home: str, owner: int | None):
        """For the palace and the Council's houses, which change hands by command: what the last resident left goes back
        to their storage, and the Emperor gets the palace's furniture the first time they come in."""
        await self.items.update_many({"guild_id": guild_id, "home": home, "user_id": {"$ne": owner}},
                                     {"$set": {"home": None, "x": None, "y": None, "rot": None}})
        if home != "palacio" or not owner:
            return
        Key = {"_id": f"{guild_id}:palacio:{owner}"}
        try:
            await self.db["city_gifts"].insert_one({**Key, "at": R.Now()})
        except Exception:
            return  # already given (or being given right now)
        Now = R.Now()
        Docs = [{"_id": uuid.uuid4().hex[:12], "guild_id": guild_id, "user_id": owner, "item": I, "home": "palacio",
                 "x": x, "y": y, "rot": r, "price": 0, "bought_at": Now, "gift": "palacio"} for I, x, y, r in PALACE]
        Used = {I for I, *_ in PALACE}
        Docs += [{"_id": uuid.uuid4().hex[:12], "guild_id": guild_id, "user_id": owner, "item": I, "home": None,
                  "x": None, "y": None, "rot": None, "price": 0, "bought_at": Now, "gift": "palacio"}
                 for I in F.CATALOG if I not in Used]
        await self.items.insert_many(Docs)

    async def Open(self, guild_id: int, home: str, settings: dict) -> dict:
        Owner, Doc = await self.Owner(guild_id, home, settings)
        if home in SPECIAL:
            await self.Settle(guild_id, home, Owner)
        Level = int((Doc or {}).get("level") or 1)
        Placed = await self.items.find({"guild_id": guild_id, "home": home}).to_list(length=None)
        Plot = P.Plot(home)
        return {"home": home, "name": Name(Plot) if Plot else SPECIAL[home], "owner": Owner, "kind": Kind(home, Level),
                "level": Level, "barrio": Plot["barrio"] if Plot else None, "items": [Public(D) for D in Placed]}

    async def Storage(self, guild_id: int, user_id: int) -> list[dict]:
        return [Public(D) for D in await self.items.find({"guild_id": guild_id, "user_id": user_id, "home": None}).to_list(length=None)]

    async def Editable(self, guild_id: int, user_id: int, home: str, settings: dict) -> dict:
        Owner, Doc = await self.Owner(guild_id, home, settings)
        if Owner != user_id:
            raise R.CityError("Solo quien vive aquí puede decorar.", 403)
        return Doc or {}

    # ---------------- money ----------------
    async def Upgrade(self, guild_id: int, user_id: int, home: str, settings: dict) -> dict:
        async with self.eco.Lock(guild_id, user_id):
            Doc = await self.Editable(guild_id, user_id, home, settings)
            if not Doc:
                raise R.CityError("Esta casa no tiene niveles.", 400)
            Level = int(Doc.get("level") or 1)
            Price = UpgradePrice(settings, Doc["barrio"], Level)
            if Price is None:
                raise R.CityError("Tu casa ya está al máximo." if Doc["barrio"] not in NEON else "Esta casa no tiene niveles.", 400)
            Moved = await self.plots.update_one({"_id": Doc["_id"], "user_id": user_id, "level": Doc.get("level")},
                                                {"$set": {"level": Level + 1}})
            if not Moved.modified_count:
                raise R.CityError("Tu casa cambió mientras tanto. Vuelve a intentarlo.", 409)
            try:
                Wallets = await J.Charge(self.eco, guild_id, user_id, Price,
                                         f"Ciudad: mejora de {Name(P.Plot(home))} a nivel {Level + 1}", ref=home)
            except InsufficientFunds as e:
                await self.plots.update_one({"_id": Doc["_id"], "user_id": user_id}, {"$set": {"level": Doc.get("level")}})
                raise R.CityError(J.Short(Price, e), 402)
        return {"level": Level + 1, "kind": Kind(home, Level + 1), "price": Price, **Wallets}

    async def Buy(self, guild_id: int, user_id: int, item: str, settings: dict) -> dict:
        if item not in F.CATALOG:
            raise R.CityError("Ese mueble no existe.", 404)
        S = R.Merge(settings)
        Name_, Price = F.CATALOG[item][0], int((S.get("furniture") or {}).get(item, F.CATALOG[item][1]))
        async with self.eco.Lock(guild_id, user_id):
            if await self.items.count_documents({"guild_id": guild_id, "user_id": user_id}) >= int(S["max_items"]):
                raise R.CityError(f"Tienes el máximo de {S['max_items']} muebles.", 400)
            try:
                Wallets = await J.Charge(self.eco, guild_id, user_id, Price, f"Ciudad: mueble {Name_}", ref=item)
            except InsufficientFunds as e:
                raise R.CityError(J.Short(Price, e), 402)
            Doc = {"_id": uuid.uuid4().hex[:12], "guild_id": guild_id, "user_id": user_id, "item": item, "home": None,
                   "x": None, "y": None, "rot": None, "price": Price, "bought_at": R.Now()}
            await self.items.insert_one(Doc)
        return {"item": Public(Doc), **Wallets}

    async def Sell(self, guild_id: int, user_id: int, item_id: str) -> dict:
        """Sells a piece back to LOJI (R.SellBack of what it cost). Gifts can't be sold."""
        async with self.eco.Lock(guild_id, user_id):
            Doc = await self.Mine(guild_id, user_id, item_id)
            if not int(Doc.get("price") or 0):
                raise R.CityError("Los regalos no se venden.", 400)
            Gone = await self.items.delete_one({"_id": Doc["_id"], "user_id": user_id})
            if not Gone.deleted_count:
                raise R.CityError("Ese mueble no es tuyo.", 404)
            Gets, Tax = R.SellBack(Doc["price"])
            Wallets = await J.Give(self.eco, guild_id, user_id, Gets, f"Ciudad: vendiste {F.CATALOG.get(Doc['item'], ('un mueble',))[0]}", ref=Doc["item"])
        return {"paid": Gets, "tax": Tax, "image": Doc.get("image"), **Wallets}

    # ---------------- moving things ----------------
    async def Mine(self, guild_id: int, user_id: int, item_id: str) -> dict:
        Doc = await self.items.find_one({"_id": str(item_id), "guild_id": guild_id})
        if not Doc or Doc["user_id"] != user_id:
            raise R.CityError("Ese mueble no es tuyo.", 404)
        return Doc

    async def Place(self, guild_id: int, user_id: int, item_id: str, home: str, x, y, rot, settings: dict) -> dict:
        Doc = await self.Mine(guild_id, user_id, item_id)
        Plot = await self.Editable(guild_id, user_id, home, settings)
        try:
            x, y = int(x), int(y or 0)
            rot = rot if F.CATALOG[Doc["item"]][2] == "wall" else int(rot or 0) % 2  # 2 and 3 showed its back
        except (TypeError, ValueError):
            raise R.CityError("Posición no válida.", 400)
        Others = [O for O in await self.items.find({"guild_id": guild_id, "home": home}).to_list(length=None) if O["_id"] != Doc["_id"]]
        Problem = Fits(Kind(home, int(Plot.get("level") or 1)), Doc["item"], x, y, rot, Others)
        if Problem:
            raise R.CityError(Problem, 409)
        await self.items.update_one({"_id": Doc["_id"]}, {"$set": {"home": home, "x": x, "y": y, "rot": rot}})
        return Public({**Doc, "x": x, "y": y, "rot": rot})

    async def Store(self, guild_id: int, user_id: int, item_id: str) -> dict:
        Doc = await self.Mine(guild_id, user_id, item_id)
        await self.items.update_one({"_id": Doc["_id"]}, {"$set": {"home": None, "x": None, "y": None, "rot": None}})
        return Public({**Doc, "x": None, "y": None, "rot": None})

    # ---------------- the Cuadro ----------------
    async def SetPicture(self, guild_id: int, user_id: int, item_id: str, channel_id: int, message_id: int):
        Doc = await self.Mine(guild_id, user_id, item_id)
        if Doc["item"] != "cuadro":
            raise R.CityError("Solo los cuadros llevan imagen.", 400)
        await self.items.update_one({"_id": Doc["_id"]}, {"$set": {"image": {"channel": channel_id, "message": message_id}}})
        return Doc.get("image")

    async def Picture(self, guild_id: int, item_id: str) -> dict | None:
        Doc = await self.items.find_one({"_id": str(item_id), "guild_id": guild_id})
        return (Doc or {}).get("image")
