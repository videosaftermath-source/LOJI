"""
Atrapabolsas, in the Casa de té (/plaza, the right corner of the tea room): a tea cart throws sacks of tea leaves at
you, you catch them and carry them to the shelf, and you dodge what else comes flying out of it.

A game is played on the page; the server starts it and, at the end, gets back what happened as a log:
- "B" a sack put on the shelf, "C" a cart unloaded (its GOALS sacks: 15, 20, 25, 30, 35), "X" a life lost, "+" a life won (a peach).

It checks the log is a possible game and could have been played in the time it took, then pays:
- Half a coin a sack (rounded down over the game), and a bonus for each cart unloaded that grows cart by cart: 10,
  20, 30, 40 and 50 (125 sacks, 62 + 150 = 212 a whole game). The later carts pay the most, so starting over after the
  first one doesn't pay.
- Three lives; one peach, in the third cart, gives one back. The game ends with no lives, or the fifth cart.
- Up to 1000 coins a day from Atrapabolsas (its own limit, apart from the ramen stall and the cart).
"""

import random
import time
from datetime import datetime, timezone

from core.city.rules import CityError
from core.economy.activity import LocalDay

COLLECTION = "plaza_sacks"
CAP = 1000
CARTS = 5
GOALS = (15, 20, 25, 30, 35)  # sacks on the shelf to unload each cart
LIVES = 3
PEACH_CARTS = (2,)  # 0-based: only the 3rd cart brings a peach
PER_SACK = 0.5
CART_BONUS = (10, 20, 30, 40, 50)
SACK_MIN = 0.5      # seconds: nobody shelves sacks faster
GAME_MAX = 40 * 60


def Coins(log: str) -> int:
    """What a game pays, from its log (before the daily limit)."""
    Carts = min(log.count("C"), CARTS)
    return int(log.count("B") * PER_SACK) + sum(CART_BONUS[:Carts])


def Valid(log) -> bool:
    if not isinstance(log, str) or len(log) > sum(GOALS) + CARTS + LIVES + 8 or set(log) - set("BCX+"):
        return False
    Cart, Shelf, Lives, Peach = 0, 0, LIVES, set()
    for I, C in enumerate(log):
        if Cart >= CARTS or Lives <= 0:
            return False  # nothing after the game is over
        if C == "B":
            if Shelf >= GOALS[Cart]:
                return False
            Shelf += 1
        elif C == "C":
            if Shelf != GOALS[Cart]:
                return False
            Cart, Shelf = Cart + 1, 0
        elif C == "X":
            Lives -= 1
        elif C == "+":
            if Cart not in PEACH_CARTS or Cart in Peach:
                return False
            Peach.add(Cart)
            Lives += 1
    return True


class Sacks:
    def __init__(self, db, economy, eco_config=None, rng: random.Random | None = None, clock=time.monotonic):
        self.col = db[COLLECTION]
        self.eco = economy
        self.eco_config = eco_config
        self.rng = rng or random.Random()
        self.clock = clock
        self.games: dict[tuple[int, int], dict] = {}

    async def Today(self) -> str:
        Config = (await self.eco_config()) if self.eco_config else None
        Offset = ((Config or {}).get("activity") or {}).get("utc_offset", -5)
        return LocalDay(datetime.now(timezone.utc), int(Offset)).isoformat()

    async def Doc(self, guild_id: int, user_id: int, today: str) -> dict:
        D = await self.col.find_one({"_id": f"{guild_id}:{user_id}"}) or {}
        return {"best": int(D.get("best", 0)), "sacks": int(D.get("sacks", 0)), "carts": int(D.get("carts", 0)),
                "earned_today": int(D.get("earned", 0)) if D.get("day") == today else 0}

    async def State(self, guild_id: int, user_id: int) -> dict:
        D = await self.Doc(guild_id, user_id, await self.Today())
        return {**D, "cap": CAP, "goals": list(GOALS), "carts_total": CARTS, "lives": LIVES, "per_sack": PER_SACK, "cart_bonus": list(CART_BONUS),
                "balance": await self.eco.Balance(guild_id, user_id)}

    async def Start(self, guild_id: int, user_id: int) -> dict:
        Id = f"{int(self.clock() * 1000):x}{self.rng.randrange(16 ** 6):06x}"
        Seed = self.rng.randrange(1 << 30)
        self.games[(guild_id, user_id)] = {"id": Id, "at": self.clock()}
        return {"game": Id, "seed": Seed}

    async def Finish(self, guild_id: int, user_id: int, game_id, log) -> dict:
        S = self.games.get((guild_id, user_id))
        Took = self.clock() - S["at"] if S else 0
        if not S or S["id"] != game_id or Took > GAME_MAX:
            raise CityError("Esa partida ya terminó.", 409)
        self.games.pop((guild_id, user_id), None)
        if not Valid(log) or log.count("B") * SACK_MIN > Took + 1:
            raise CityError("Esa partida no cuadra con lo que duró.", 400)
        Earned = Coins(log)
        Sacks_, Carts = log.count("B"), log.count("C")
        Today = await self.Today()
        async with self.eco.Lock(guild_id, user_id):
            D = await self.Doc(guild_id, user_id, Today)
            Paid = max(0, min(Earned, CAP - D["earned_today"]))
            await self.col.update_one(
                {"_id": f"{guild_id}:{user_id}"},
                {"$set": {"day": Today, "earned": D["earned_today"] + Paid, "best": max(D["best"], Earned)},
                 "$inc": {"sacks": Sacks_, "carts": Carts, "games": 1}, "$setOnInsert": {"guild_id": guild_id, "user_id": user_id}},
                upsert=True)
            if Paid:
                await self.eco.Add(guild_id, user_id, Paid, f"Atrapabolsas: {Sacks_} sacos de té", ref="sacks")
        return {"sacks": Sacks_, "carts": Carts, "won": Carts >= CARTS, "earned": Earned, "coins": Paid,
                "earned_today": D["earned_today"] + Paid, "cap": CAP, "best": max(D["best"], Earned),
                "new_best": Earned > D["best"], "balance": await self.eco.Balance(guild_id, user_id)}
