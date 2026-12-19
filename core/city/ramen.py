"""
El puesto de ramen (/plaza/ramen): bowls come down a conveyor belt, you put in what the order on the board asks for.

A shift is played on the page; the server starts it and, at the end, gets back what happened bowl by bowl: a log
of "O" (a bowl served right) and "X" (a mistake: a wrong ingredient, or a bowl that reached the end of the belt).
It checks the log is a possible shift and could have been played in the time it took, then pays:

- 5 coins a bowl, plus a tip for bowls served in a row: +2 from the 6th in a row, +4 from the 11th... up to +10.
- The shift ends with 40 bowls served or 5 mistakes (or when you stop).
- Up to 1500 coins a day from the stall (its own limit, apart from fishing and the cart).

The endless mode (core/city/endless.py) has no 40 bowls: the shift ends at 5 mistakes, pays 30% less (the same daily
limit) and its bowls make the weekly ranking.
"""

import random
import time
from datetime import datetime, timezone

from core.city import endless as EN
from core.city.rules import CityError
from core.economy.activity import LocalDay

COLLECTION = "plaza_ramen"
CAP = 1500
BOWLS = 40          # a full shift
MISTAKES = 5        # the shift ends at this many
PER_BOWL = 5
TIP_EVERY = 5       # bowls in a row for each tip level
TIP_STEP = 2        # coins per tip level
TIP_MAX = 5         # levels: up to +10 a bowl
BOWL_MIN = 1.5      # seconds: nobody serves a bowl faster
SHIFT_MAX = 40 * 60
ENDLESS_MAX = 90 * 60  # an endless shift older than this is gone


def Coins(log: str) -> int:
    """What a shift pays, from its log (before the daily limit)."""
    Total, Run = 0, 0
    for C in log:
        if C == "O":
            Total += PER_BOWL + TIP_STEP * min(TIP_MAX, Run // TIP_EVERY)
            Run += 1
        else:
            Run = 0
    return Total


def Valid(log, endless: bool = False) -> bool:
    Most = int(ENDLESS_MAX / BOWL_MIN) if endless else BOWLS
    if not isinstance(log, str) or len(log) > Most + MISTAKES or set(log) - {"O", "X"}:
        return False
    Served, Missed = log.count("O"), log.count("X")
    if Served > Most or Missed > MISTAKES:
        return False
    # nothing after the shift is over
    Ended = (not endless and log[:-1].count("O") >= BOWLS) or log[:-1].count("X") >= MISTAKES
    return not Ended


class Ramen:
    def __init__(self, db, economy, eco_config=None, rng: random.Random | None = None, clock=time.monotonic):
        self.col = db[COLLECTION]
        self.eco = economy
        self.eco_config = eco_config
        self.rng = rng or random.Random()
        self.clock = clock
        self.shifts: dict[tuple[int, int], dict] = {}
        self.board = EN.Board(db, "ramen")

    async def Today(self) -> str:
        Config = (await self.eco_config()) if self.eco_config else None
        Offset = ((Config or {}).get("activity") or {}).get("utc_offset", -5)
        return LocalDay(datetime.now(timezone.utc), int(Offset)).isoformat()

    async def Doc(self, guild_id: int, user_id: int, today: str) -> dict:
        D = await self.col.find_one({"_id": f"{guild_id}:{user_id}"}) or {}
        return {"best": int(D.get("best", 0)), "bowls": int(D.get("bowls", 0)), "endless_best": int(D.get("endless_best", 0)),
                "earned_today": int(D.get("earned", 0)) if D.get("day") == today else 0}

    async def State(self, guild_id: int, user_id: int) -> dict:
        Today = await self.Today()
        D = await self.Doc(guild_id, user_id, Today)
        W = EN.Week(Today)
        return {**D, "cap": CAP, "per_bowl": PER_BOWL, "shift": BOWLS, "mistakes": MISTAKES, "endless_rate": EN.RATE,
                "week": W, "week_best": await self.board.Mine(guild_id, W, user_id),
                "ranking": await self.board.Ranking(guild_id, W), "balance": await self.eco.Balance(guild_id, user_id)}

    async def Start(self, guild_id: int, user_id: int, mode=None) -> dict:
        Id = f"{int(self.clock() * 1000):x}{self.rng.randrange(16 ** 6):06x}"
        Seed = self.rng.randrange(1 << 30)
        Endless = mode == "infinito"
        self.shifts[(guild_id, user_id)] = {"id": Id, "at": self.clock(), "endless": Endless}
        return {"shift": Id, "seed": Seed, "mode": "infinito" if Endless else "normal"}

    async def Finish(self, guild_id: int, user_id: int, shift_id, log, name=None, avatar=None) -> dict:
        S = self.shifts.get((guild_id, user_id))
        Took = self.clock() - S["at"] if S else 0
        Endless = bool(S and S.get("endless"))
        if not S or S["id"] != shift_id or Took > (ENDLESS_MAX if Endless else SHIFT_MAX):
            raise CityError("Ese turno ya terminó.", 409)
        self.shifts.pop((guild_id, user_id), None)
        if not Valid(log, Endless) or log.count("O") * BOWL_MIN > Took + 1:
            raise CityError("Ese turno no cuadra con lo que duró.", 400)
        Bowls = log.count("O")
        Earned = EN.Pay(Coins(log)) if Endless else Coins(log)
        Today = await self.Today()
        async with self.eco.Lock(guild_id, user_id):
            D = await self.Doc(guild_id, user_id, Today)
            Paid = max(0, min(Earned, CAP - D["earned_today"]))
            Set = {"day": Today, "earned": D["earned_today"] + Paid}
            if Endless:
                Set["endless_best"] = max(D["endless_best"], Bowls)
            else:
                Set["best"] = max(D["best"], Earned)
            await self.col.update_one(
                {"_id": f"{guild_id}:{user_id}"},
                {"$set": Set, "$inc": {"bowls": Bowls, "shifts": 1}, "$setOnInsert": {"guild_id": guild_id, "user_id": user_id}},
                upsert=True)
            if Paid:
                Why = f"Puesto de ramen{' (infinito)' if Endless else ''}: {Bowls} cuencos"
                await self.eco.Add(guild_id, user_id, Paid, Why, ref="ramen")
        Out = {"mode": "infinito" if Endless else "normal", "bowls": Bowls, "mistakes": log.count("X"), "earned": Earned,
               "coins": Paid, "earned_today": D["earned_today"] + Paid, "cap": CAP, "balance": await self.eco.Balance(guild_id, user_id)}
        if Endless:
            Rank = await self.board.Add(guild_id, EN.Week(Today), user_id, Bowls, name, avatar)
            return {**Out, **Rank, "best": D["best"], "endless_best": max(D["endless_best"], Bowls),
                    "new_best": Bowls > D["endless_best"]}
        return {**Out, "best": max(D["best"], Earned), "endless_best": D["endless_best"], "new_best": Earned > D["best"]}
