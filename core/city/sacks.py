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

The endless mode (core/city/endless.py): after the fifth cart they keep coming, each like the fifth (35 sacks, +50),
with a peach every third cart; the game ends with no lives. It pays 30% less (the same daily limit) and its sacks make
the weekly ranking.
"""

import random
import time
from datetime import datetime, timezone

from core.city import endless as EN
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
ENDLESS_MAX = 90 * 60  # an endless game older than this is gone


def Goal(cart: int) -> int:
    return GOALS[min(cart, CARTS - 1)]


def Bonus(cart: int) -> int:
    return CART_BONUS[min(cart, CARTS - 1)]


def HasPeach(cart: int, endless: bool) -> bool:
    return cart in PEACH_CARTS or (endless and cart % 3 == 2)


def Coins(log: str, endless: bool = False) -> int:
    """What a game pays, from its log (before the daily limit); the endless mode pays EN.RATE of it."""
    Carts = log.count("C") if endless else min(log.count("C"), CARTS)
    Full = int(log.count("B") * PER_SACK) + sum(Bonus(I) for I in range(Carts))
    return EN.Pay(Full) if endless else Full


def Valid(log, endless: bool = False) -> bool:
    Most = int(ENDLESS_MAX / SACK_MIN) * 2 if endless else sum(GOALS) + CARTS + LIVES + 8
    if not isinstance(log, str) or len(log) > Most or set(log) - set("BCX+"):
        return False
    Cart, Shelf, Lives, Peach = 0, 0, LIVES, set()
    for I, C in enumerate(log):
        if (Cart >= CARTS and not endless) or Lives <= 0:
            return False  # nothing after the game is over
        if C == "B":
            if Shelf >= Goal(Cart):
                return False
            Shelf += 1
        elif C == "C":
            if Shelf != Goal(Cart):
                return False
            Cart, Shelf = Cart + 1, 0
        elif C == "X":
            Lives -= 1
        elif C == "+":
            if not HasPeach(Cart, endless) or Cart in Peach:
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
        self.board = EN.Board(db, "sacks")

    async def Today(self) -> str:
        Config = (await self.eco_config()) if self.eco_config else None
        Offset = ((Config or {}).get("activity") or {}).get("utc_offset", -5)
        return LocalDay(datetime.now(timezone.utc), int(Offset)).isoformat()

    async def Doc(self, guild_id: int, user_id: int, today: str) -> dict:
        D = await self.col.find_one({"_id": f"{guild_id}:{user_id}"}) or {}
        return {"best": int(D.get("best", 0)), "sacks": int(D.get("sacks", 0)), "carts": int(D.get("carts", 0)),
                "endless_best": int(D.get("endless_best", 0)),
                "earned_today": int(D.get("earned", 0)) if D.get("day") == today else 0}

    async def State(self, guild_id: int, user_id: int) -> dict:
        Today = await self.Today()
        D = await self.Doc(guild_id, user_id, Today)
        W = EN.Week(Today)
        return {**D, "cap": CAP, "goals": list(GOALS), "carts_total": CARTS, "lives": LIVES, "per_sack": PER_SACK, "cart_bonus": list(CART_BONUS),
                "endless_rate": EN.RATE, "week": W, "week_best": await self.board.Mine(guild_id, W, user_id),
                "ranking": await self.board.Ranking(guild_id, W), "balance": await self.eco.Balance(guild_id, user_id)}

    async def Start(self, guild_id: int, user_id: int, mode=None) -> dict:
        Id = f"{int(self.clock() * 1000):x}{self.rng.randrange(16 ** 6):06x}"
        Seed = self.rng.randrange(1 << 30)
        Endless = mode == "infinito"
        self.games[(guild_id, user_id)] = {"id": Id, "at": self.clock(), "endless": Endless}
        return {"game": Id, "seed": Seed, "mode": "infinito" if Endless else "normal"}

    async def Finish(self, guild_id: int, user_id: int, game_id, log, name=None, avatar=None) -> dict:
        S = self.games.get((guild_id, user_id))
        Took = self.clock() - S["at"] if S else 0
        Endless = bool(S and S.get("endless"))
        if not S or S["id"] != game_id or Took > (ENDLESS_MAX if Endless else GAME_MAX):
            raise CityError("Esa partida ya terminó.", 409)
        self.games.pop((guild_id, user_id), None)
        if not Valid(log, Endless) or log.count("B") * SACK_MIN > Took + 1:
            raise CityError("Esa partida no cuadra con lo que duró.", 400)
        Earned = Coins(log, Endless)
        Sacks_, Carts = log.count("B"), log.count("C")
        Today = await self.Today()
        async with self.eco.Lock(guild_id, user_id):
            D = await self.Doc(guild_id, user_id, Today)
            Paid = max(0, min(Earned, CAP - D["earned_today"]))
            Set = {"day": Today, "earned": D["earned_today"] + Paid}
            if Endless:
                Set["endless_best"] = max(D["endless_best"], Sacks_)
            else:
                Set["best"] = max(D["best"], Earned)
            await self.col.update_one(
                {"_id": f"{guild_id}:{user_id}"},
                {"$set": Set, "$inc": {"sacks": Sacks_, "carts": Carts, "games": 1}, "$setOnInsert": {"guild_id": guild_id, "user_id": user_id}},
                upsert=True)
            if Paid:
                Why = f"Atrapabolsas{' (infinito)' if Endless else ''}: {Sacks_} sacos de té"
                await self.eco.Add(guild_id, user_id, Paid, Why, ref="sacks")
        Out = {"mode": "infinito" if Endless else "normal", "sacks": Sacks_, "carts": Carts, "won": not Endless and Carts >= CARTS,
               "earned": Earned, "coins": Paid, "earned_today": D["earned_today"] + Paid, "cap": CAP,
               "balance": await self.eco.Balance(guild_id, user_id)}
        if Endless:
            Rank = await self.board.Add(guild_id, EN.Week(Today), user_id, Sacks_, name, avatar)
            return {**Out, **Rank, "best": D["best"], "endless_best": max(D["endless_best"], Sacks_),
                    "new_best": Sacks_ > D["endless_best"]}
        return {**Out, "best": max(D["best"], Earned), "endless_best": D["endless_best"], "new_best": Earned > D["best"]}
