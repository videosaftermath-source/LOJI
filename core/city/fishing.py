"""
Fishing at the ends of the Plaza's piers.

How a catch goes (the server decides everything that matters, the page only plays it):
1. Cast (POST /api/plaza/fish/cast {power, night}): the server picks the fish now (deeper water, rarer fish) and when
   it will bite. The page only learns when.
2. Hook (POST .../hook): you tap when it bites. Too early or too late and it gets away. The page gets how the fish
   moves (how hard it fights), not which fish it is.
3. Land (POST .../land {ok}): the fight is played on the page; the server checks it lasted long enough for that fish.
   The fish goes into your basket with a random size.
4. Sell (POST .../sell): coins for what's in the basket, up to a daily limit that grows with the rod.

There's one rod for everyone, with 3 levels (only coins: fish turn into coins, so Jade can't buy a better rod).
"""

import random
import time
from datetime import datetime, timezone

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from core.city.rules import CityError
from core.economy.activity import LocalDay
from core.economy.service import InsufficientFunds

COLLECTION = "plaza_fishing"
BASKET_MAX = 30

# level: (price to reach it, daily coin limit, share of the fight bar your zone covers, wait for a bite (s), bite window (s))
RODS = {
    1: {"price": 0, "cap": 1500, "zone": 0.32, "wait": (1.5, 4.5), "window": 1.8, "name": "Caña de bambú"},
    2: {"price": 1000, "cap": 2000, "zone": 0.37, "wait": (1.2, 3.5), "window": 2.0, "name": "Caña de roble"},
    3: {"price": 1500, "cap": 2500, "zone": 0.42, "wait": (1.0, 2.5), "window": 2.2, "name": "Caña de laca roja"},
}

RARITY = {  # weight in shallow water, weight in deep water, and how the fight feels
    "comun": {"name": "Común", "shallow": 70, "deep": 40},
    "poco": {"name": "Poco común", "shallow": 22, "deep": 32},
    "raro": {"name": "Raro", "shallow": 6.5, "deep": 18},
    "epico": {"name": "Épico", "shallow": 1.3, "deep": 8},
    "legendario": {"name": "Legendario", "shallow": 0.2, "deep": 2},
}

# id: (name, rarity, price, size cm (min, max), when ("" any, "noche", "dia"), shape, difficulty 1-5, way it moves)
# Prices: commons 3-6, legendaries 100-110. At a normal pace (about 200 fish an hour) the first rod's daily limit
# fills in roughly 40 minutes, the third rod's in about an hour.
FISH = {
    "sardina": ("Sardina", "comun", 3, (12, 22), "", "fish", 1, "suave"),
    "caballa": ("Caballa", "comun", 4, (20, 40), "", "fish", 1, "suave"),
    "carpa-gris": ("Carpa gris", "comun", 5, (25, 55), "", "fish", 2, "suave"),
    "gobio": ("Gobio", "comun", 3, (8, 15), "", "fish", 1, "saltos"),
    "calamar": ("Calamar", "comun", 6, (15, 35), "noche", "squid", 2, "saltos"),
    "dorada": ("Dorada", "poco", 10, (20, 45), "", "fish", 2, "suave"),
    "lubina": ("Lubina", "poco", 12, (30, 70), "", "fish", 3, "suave"),
    "pez-globo": ("Pez globo", "poco", 10, (10, 30), "", "round", 2, "flota"),
    "anguila": ("Anguila", "poco", 14, (40, 100), "noche", "eel", 3, "nerviosa"),
    "cangrejo-azul": ("Cangrejo azul", "poco", 11, (8, 20), "dia", "crab", 2, "hunde"),
    "carpa-koi": ("Carpa koi", "raro", 22, (40, 80), "", "fish", 3, "suave"),
    "pez-luna": ("Pez luna", "raro", 24, (60, 180), "dia", "round", 3, "flota"),
    "atun-rojo": ("Atún rojo", "raro", 28, (80, 220), "", "fish", 4, "nerviosa"),
    "medusa-luz": ("Medusa de luz", "raro", 22, (15, 50), "noche", "jelly", 2, "flota"),
    "koi-dorada": ("Koi dorada", "epico", 50, (50, 90), "", "fish", 4, "saltos"),
    "pez-linterna": ("Pez linterna", "epico", 52, (20, 45), "noche", "fish", 4, "nerviosa"),
    "pez-remo": ("Pez remo", "epico", 58, (150, 400), "", "eel", 4, "hunde"),
    "raya-estrellada": ("Raya estrellada", "epico", 45, (60, 160), "dia", "flat", 3, "saltos"),
    "pez-dragon": ("Pez dragón", "legendario", 100, (90, 160), "", "eel", 5, "nerviosa"),
    "koi-celestial": ("Koi celestial", "legendario", 110, (70, 120), "noche", "fish", 5, "saltos"),
}
ORDER = list(FISH)  # the sprites in web/public/plaza/fish.png follow this order

HOOK_EARLY = 0.15   # seconds of slack for a tap a bit before the bite (network)
HOOK_LATE = 0.9     # extra seconds after the window, for the network too
FIGHT_MIN = {1: 1.5, 2: 2.0, 3: 2.5, 4: 3.0, 5: 3.5}  # the shortest honest fight, by difficulty
FIGHT_MAX = 90.0
CAST_MAX_AGE = 60.0


def Fish(fish_id: str) -> dict:
    N, Rarity, Price, Size, When, Shape, Diff, Moves = FISH[fish_id]
    return {"id": fish_id, "name": N, "rarity": Rarity, "rarity_name": RARITY[Rarity]["name"], "price": Price,
            "size": list(Size), "when": When, "shape": Shape, "difficulty": Diff, "moves": Moves,
            "sprite": ORDER.index(fish_id)}


def Catalog() -> list[dict]:
    return [Fish(F) for F in ORDER]


def Pick(power: float, night: bool, rng: random.Random) -> str:
    """Which fish bites: deeper casts (more power) make rarer fish likelier; some fish only come by day or by night."""
    P = max(0.0, min(1.0, power))
    Weights = {R: V["shallow"] + (V["deep"] - V["shallow"]) * P for R, V in RARITY.items()}
    Rarity = rng.choices(list(Weights), weights=list(Weights.values()))[0]
    Pool = [F for F in ORDER if FISH[F][1] == Rarity and FISH[F][4] in ("", "noche" if night else "dia")]
    return rng.choice(Pool)


class Fishing:
    def __init__(self, db, economy, eco_config=None, rng: random.Random | None = None, clock=time.monotonic):
        self.col = db[COLLECTION]
        self.eco = economy
        self.eco_config = eco_config  # async () -> economy config, for the server's day (activity.utc_offset)
        self.rng = rng or random.Random()
        self.clock = clock
        self.casts: dict[tuple[int, int], dict] = {}  # (guild, user) -> the cast in the water

    async def Today(self) -> str:
        Config = (await self.eco_config()) if self.eco_config else None
        Offset = ((Config or {}).get("activity") or {}).get("utc_offset", -5)
        return LocalDay(datetime.now(timezone.utc), int(Offset)).isoformat()

    async def Doc(self, guild_id: int, user_id: int) -> dict:
        D = await self.col.find_one({"_id": f"{guild_id}:{user_id}"}) or {}
        Today = await self.Today()
        return {"rod": int(D.get("rod", 1)), "basket": D.get("basket", []),
                "sold_today": int(D.get("sold", 0)) if D.get("day") == Today else 0, "caught": int(D.get("caught", 0))}

    async def State(self, guild_id: int, user_id: int) -> dict:
        D = await self.Doc(guild_id, user_id)
        Rod = RODS[D["rod"]]
        Next = RODS.get(D["rod"] + 1)
        return {"rod": {"level": D["rod"], "name": Rod["name"], "cap": Rod["cap"], "zone": Rod["zone"]},
                "next": {"level": D["rod"] + 1, "name": Next["name"], "price": Next["price"], "cap": Next["cap"]} if Next else None,
                "basket": D["basket"], "basket_max": BASKET_MAX, "sold_today": D["sold_today"], "cap": Rod["cap"],
                "caught": D["caught"], "fish": Catalog(), "balance": await self.eco.Balance(guild_id, user_id)}

    # ---------------- a catch ----------------
    async def Cast(self, guild_id: int, user_id: int, power, night) -> dict:
        D = await self.Doc(guild_id, user_id)
        if len(D["basket"]) >= BASKET_MAX:
            raise CityError("Tu cesta está llena: vende los peces primero.", 400)
        try:
            P = float(power)
        except (TypeError, ValueError):
            P = 0.0
        Rod = RODS[D["rod"]]
        Fish_ = Pick(P if P == P else 0.0, bool(night), self.rng)
        Wait = self.rng.uniform(*Rod["wait"])
        Now = self.clock()
        Id = f"{int(Now * 1000):x}{self.rng.randrange(16 ** 6):06x}"
        self.casts[(guild_id, user_id)] = {"id": Id, "fish": Fish_, "bite": Now + Wait, "window": Rod["window"],
                                           "hooked": None, "at": Now}
        return {"cast": Id, "bite_in": round(Wait, 3), "window": Rod["window"]}

    def Current(self, guild_id: int, user_id: int, cast_id) -> dict:
        C = self.casts.get((guild_id, user_id))
        if not C or C["id"] != cast_id or self.clock() - C["at"] > CAST_MAX_AGE + FIGHT_MAX:
            raise CityError("Ese lance ya no está en el agua.", 409)
        return C

    async def Hook(self, guild_id: int, user_id: int, cast_id) -> dict:
        C = self.Current(guild_id, user_id, cast_id)
        Now = self.clock()
        if C["hooked"] is not None:
            raise CityError("Ya tienes ese pez enganchado.", 409)
        if Now < C["bite"] - HOOK_EARLY:
            self.casts.pop((guild_id, user_id), None)
            return {"hooked": False, "why": "Tiraste antes de tiempo y el pez se asustó."}
        if Now > C["bite"] + C["window"] + HOOK_LATE:
            self.casts.pop((guild_id, user_id), None)
            return {"hooked": False, "why": "Tarde: el pez se llevó el cebo."}
        C["hooked"] = Now
        F = Fish(C["fish"])
        # how it fights, not what it is: the page finds out when it lands it
        return {"hooked": True, "difficulty": F["difficulty"], "moves": F["moves"], "rarity": F["rarity"],
                "seed": self.rng.randrange(1 << 30)}

    async def Land(self, guild_id: int, user_id: int, cast_id, ok) -> dict:
        C = self.Current(guild_id, user_id, cast_id)
        if C["hooked"] is None:
            raise CityError("Primero hay que engancharlo.", 409)
        self.casts.pop((guild_id, user_id), None)
        F = Fish(C["fish"])
        Took = self.clock() - C["hooked"]
        if not ok:
            return {"landed": False, "why": "Se soltó…"}
        if Took < FIGHT_MIN[F["difficulty"]] or Took > FIGHT_MAX:
            return {"landed": False, "why": "Se soltó…"}
        Lo, Hi = F["size"]
        Size = round(Lo + (Hi - Lo) * self.rng.random() ** 1.6, 1)  # big ones are rarer
        Caught = {"fish": F["id"], "size": Size, "price": F["price"], "ts": int(time.time())}
        try:
            Doc = await self.col.find_one_and_update(
                {"_id": f"{guild_id}:{user_id}", f"basket.{BASKET_MAX - 1}": {"$exists": False}},
                {"$push": {"basket": Caught}, "$inc": {"caught": 1}, "$setOnInsert": {"guild_id": guild_id, "user_id": user_id}},
                upsert=True, return_document=ReturnDocument.AFTER)
        except DuplicateKeyError:  # the basket filled up meanwhile
            raise CityError("Tu cesta está llena: vende los peces primero.", 400)
        return {"landed": True, "fish": F, "size": Size, "basket": len((Doc or {}).get("basket", []))}

    # ---------------- coins ----------------
    async def Sell(self, guild_id: int, user_id: int) -> dict:
        """Sells the basket, oldest first, until the daily limit. What doesn't fit stays for tomorrow."""
        async with self.eco.Lock(guild_id, user_id):
            D = await self.Doc(guild_id, user_id)
            if not D["basket"]:
                raise CityError("Tu cesta está vacía.", 400)
            Cap = RODS[D["rod"]]["cap"]
            Room = Cap - D["sold_today"]
            if Room <= 0:
                raise CityError(f"Hoy ya vendiste el máximo ({Cap:,} monedas). Vuelve mañana.".replace(",", "."), 400)
            Sold, Kept, Total = [], [], 0
            for F in D["basket"]:
                if not Kept and Total + F["price"] <= Room:
                    Sold.append(F)
                    Total += F["price"]
                else:
                    Kept.append(F)
            if not Sold:
                raise CityError("El pez más antiguo de tu cesta ya no cabe en lo que te queda por vender hoy.", 400)
            Today = await self.Today()
            await self.col.update_one({"_id": f"{guild_id}:{user_id}"},
                                      {"$set": {"basket": Kept, "day": Today, "sold": D["sold_today"] + Total}})
            await self.eco.Add(guild_id, user_id, Total, f"Pesca: {len(Sold)} peces", ref="fishing")
        return {"sold": len(Sold), "coins": Total, "kept": len(Kept), "sold_today": D["sold_today"] + Total, "cap": Cap,
                "balance": await self.eco.Balance(guild_id, user_id)}

    async def Upgrade(self, guild_id: int, user_id: int) -> dict:
        async with self.eco.Lock(guild_id, user_id):
            D = await self.Doc(guild_id, user_id)
            Next = RODS.get(D["rod"] + 1)
            if not Next:
                raise CityError("Tu caña ya está al máximo.", 400)
            try:
                await self.eco.Remove(guild_id, user_id, Next["price"], f"Pesca: {Next['name']}", ref="fishing")
            except InsufficientFunds as e:
                Have = f"{e.balance:,}".replace(",", ".")
                raise CityError(f"No te alcanza: cuesta {Next['price']:,} y tienes {Have}.".replace(",", "."), 400)
            await self.col.update_one({"_id": f"{guild_id}:{user_id}"},
                                      {"$set": {"rod": D["rod"] + 1}, "$setOnInsert": {"guild_id": guild_id, "user_id": user_id}},
                                      upsert=True)
        return await self.State(guild_id, user_id)
