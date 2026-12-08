"""
El puesto de ramen (/plaza/ramen): bowls come down a conveyor belt, you put in what the order on the board asks for.

A shift is played on the page; the server starts it and, at the end, gets back what happened bowl by bowl: a log
of "O" (a bowl served right) and "X" (a mistake: a wrong ingredient, or a bowl that reached the end of the belt).
It checks the log is a possible shift and could have been played in the time it took, then pays:

- 5 coins a bowl, plus a tip for bowls served in a row: +2 from the 6th in a row, +4 from the 11th... up to +10.
- The shift ends with 40 bowls served or 5 mistakes (or when you stop).
- Up to 1500 coins a day from the stall (its own limit, apart from fishing and the cart).
"""

import random
import time
from datetime import datetime, timezone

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


def Valid(log) -> bool:
    if not isinstance(log, str) or len(log) > BOWLS + MISTAKES or set(log) - {"O", "X"}:
        return False
    Served, Missed = log.count("O"), log.count("X")
    if Served > BOWLS or Missed > MISTAKES:
        return False
    # nothing after the shift is over
    Ended = log[:-1].count("O") >= BOWLS or log[:-1].count("X") >= MISTAKES
    return not Ended


class Ramen:
    def __init__(self, db, economy, eco_config=None, rng: random.Random | None = None, clock=time.monotonic):
        self.col = db[COLLECTION]
        self.eco = economy
        self.eco_config = eco_config
        self.rng = rng or random.Random()
        self.clock = clock
        self.shifts: dict[tuple[int, int], dict] = {}

    async def Today(self) -> str:
        Config = (await self.eco_config()) if self.eco_config else None
        Offset = ((Config or {}).get("activity") or {}).get("utc_offset", -5)
        return LocalDay(datetime.now(timezone.utc), int(Offset)).isoformat()

    async def Doc(self, guild_id: int, user_id: int, today: str) -> dict:
        D = await self.col.find_one({"_id": f"{guild_id}:{user_id}"}) or {}
        return {"best": int(D.get("best", 0)), "bowls": int(D.get("bowls", 0)),
                "earned_today": int(D.get("earned", 0)) if D.get("day") == today else 0}

    async def State(self, guild_id: int, user_id: int) -> dict:
        D = await self.Doc(guild_id, user_id, await self.Today())
        return {**D, "cap": CAP, "per_bowl": PER_BOWL, "shift": BOWLS, "mistakes": MISTAKES,
                "balance": await self.eco.Balance(guild_id, user_id)}

    async def Start(self, guild_id: int, user_id: int) -> dict:
        Id = f"{int(self.clock() * 1000):x}{self.rng.randrange(16 ** 6):06x}"
        Seed = self.rng.randrange(1 << 30)
        self.shifts[(guild_id, user_id)] = {"id": Id, "at": self.clock()}
        return {"shift": Id, "seed": Seed}

    async def Finish(self, guild_id: int, user_id: int, shift_id, log) -> dict:
        S = self.shifts.get((guild_id, user_id))
        Took = self.clock() - S["at"] if S else 0
        if not S or S["id"] != shift_id or Took > SHIFT_MAX:
            raise CityError("Ese turno ya terminó.", 409)
        self.shifts.pop((guild_id, user_id), None)
        if not Valid(log) or log.count("O") * BOWL_MIN > Took + 1:
            raise CityError("Ese turno no cuadra con lo que duró.", 400)
        Earned = Coins(log)
        Today = await self.Today()
        async with self.eco.Lock(guild_id, user_id):
            D = await self.Doc(guild_id, user_id, Today)
            Paid = max(0, min(Earned, CAP - D["earned_today"]))
            await self.col.update_one(
                {"_id": f"{guild_id}:{user_id}"},
                {"$set": {"day": Today, "earned": D["earned_today"] + Paid, "best": max(D["best"], Earned)},
                 "$inc": {"bowls": log.count("O"), "shifts": 1}, "$setOnInsert": {"guild_id": guild_id, "user_id": user_id}},
                upsert=True)
            if Paid:
                await self.eco.Add(guild_id, user_id, Paid, f"Puesto de ramen: {log.count('O')} cuencos", ref="ramen")
        return {"bowls": log.count("O"), "mistakes": log.count("X"), "earned": Earned, "coins": Paid,
                "earned_today": D["earned_today"] + Paid, "cap": CAP, "best": max(D["best"], Earned),
                "new_best": Earned > D["best"], "balance": await self.eco.Balance(guild_id, user_id)}
