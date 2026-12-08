"""
Las vías del Sótano: a mine cart ride through the tunnels under the city (its own page, /plaza/vias).

The ride is played on the page: lean into the curves, do tricks on the straights, reach stations. The server only
starts a run, then checks that the score it gets back is possible for how long the run lasted, pays coins
(score / 10, up to a daily limit) and keeps the personal best and the weekly ranking.

How a run goes:
1. Start (POST /api/plaza/cart/start): the server gives a run id and the seed of the track (same tunnel for the
   page and for anyone replaying it).
2. Finish (POST /api/plaza/cart/finish {run, score, stations}): once, when you crash or get off at a station.
"""

import random
import time
from datetime import datetime, timezone

from core.city.rules import CityError
from core.economy.activity import LocalDay

COLLECTION = "plaza_cart"
WEEK_COLLECTION = "plaza_cart_week"

CAP = 1500            # coins a day from the cart
COINS_PER = 10        # points for one coin
MAX_RATE = 60         # points a second nobody can beat: non-stop spins at x3 standing up are about 50
STATION_BONUS = 50    # points for reaching each station
STATION_MIN = 18      # seconds: the shortest ride between two stations, at top speed
RUN_MAX = 30 * 60     # a run older than this is gone
TOP = 10


def Week(day: str) -> str:
    Y, W, _ = datetime.fromisoformat(day).isocalendar()
    return f"{Y}-W{W:02d}"


class Cart:
    def __init__(self, db, economy, eco_config=None, rng: random.Random | None = None, clock=time.monotonic):
        self.col = db[COLLECTION]
        self.week = db[WEEK_COLLECTION]
        self.eco = economy
        self.eco_config = eco_config
        self.rng = rng or random.Random()
        self.clock = clock
        self.runs: dict[tuple[int, int], dict] = {}  # (guild, user) -> the run on the tracks

    async def Today(self) -> str:
        Config = (await self.eco_config()) if self.eco_config else None
        Offset = ((Config or {}).get("activity") or {}).get("utc_offset", -5)
        return LocalDay(datetime.now(timezone.utc), int(Offset)).isoformat()

    async def Doc(self, guild_id: int, user_id: int, today: str) -> dict:
        D = await self.col.find_one({"_id": f"{guild_id}:{user_id}"}) or {}
        return {"best": int(D.get("best", 0)), "runs": int(D.get("runs", 0)),
                "earned_today": int(D.get("earned", 0)) if D.get("day") == today else 0}

    async def Ranking(self, guild_id: int, week: str) -> list:
        Rows = await self.week.find({"guild_id": guild_id, "week": week}).sort([("score", -1), ("at", 1)]).limit(TOP).to_list(TOP)
        return [{"id": str(R["user_id"]), "name": R.get("name") or "?", "avatar": R.get("avatar"), "score": int(R["score"])}
                for R in Rows]

    async def State(self, guild_id: int, user_id: int) -> dict:
        Today = await self.Today()
        D = await self.Doc(guild_id, user_id, Today)
        W = Week(Today)
        Mine = await self.week.find_one({"_id": f"{guild_id}:{W}:{user_id}"}) or {}
        return {**D, "cap": CAP, "coins_per": COINS_PER, "week": W, "week_best": int(Mine.get("score", 0)),
                "ranking": await self.Ranking(guild_id, W), "balance": await self.eco.Balance(guild_id, user_id)}

    async def Start(self, guild_id: int, user_id: int) -> dict:
        Id = f"{int(self.clock() * 1000):x}{self.rng.randrange(16 ** 6):06x}"
        Seed = self.rng.randrange(1 << 30)
        self.runs[(guild_id, user_id)] = {"id": Id, "at": self.clock(), "seed": Seed}
        return {"run": Id, "seed": Seed}

    async def Finish(self, guild_id: int, user_id: int, run_id, score, stations, name=None, avatar=None) -> dict:
        R = self.runs.get((guild_id, user_id))
        Took = self.clock() - R["at"] if R else 0
        if not R or R["id"] != run_id or Took > RUN_MAX:
            raise CityError("Esa partida ya terminó.", 409)
        self.runs.pop((guild_id, user_id), None)
        try:
            Score, Stations = int(score), int(stations)
        except (TypeError, ValueError):
            raise CityError("Partida no válida.", 400)
        # what the page says has to fit in the time it took
        if Score < 0 or Stations < 0 or Stations * STATION_MIN > Took + 1 or Score > Took * MAX_RATE + Stations * STATION_BONUS:
            raise CityError("Esa puntuación no cuadra con lo que duró la partida.", 400)

        Today = await self.Today()
        async with self.eco.Lock(guild_id, user_id):
            D = await self.Doc(guild_id, user_id, Today)
            Coins = max(0, min(Score // COINS_PER, CAP - D["earned_today"]))
            await self.col.update_one(
                {"_id": f"{guild_id}:{user_id}"},
                {"$set": {"day": Today, "earned": D["earned_today"] + Coins, "best": max(D["best"], Score)},
                 "$inc": {"runs": 1}, "$setOnInsert": {"guild_id": guild_id, "user_id": user_id}},
                upsert=True)
            if Coins:
                await self.eco.Add(guild_id, user_id, Coins, f"Las vías del Sótano: {Score} puntos", ref="cart")

        W = Week(Today)
        Before = await self.Ranking(guild_id, W)
        Old = await self.week.find_one({"_id": f"{guild_id}:{W}:{user_id}"}) or {}
        WeekBest = Score > int(Old.get("score", 0))
        if WeekBest and Score > 0:
            await self.week.update_one(
                {"_id": f"{guild_id}:{W}:{user_id}"},
                {"$set": {"guild_id": guild_id, "week": W, "user_id": user_id, "score": Score, "at": time.time(),
                          "name": name, "avatar": avatar}},
                upsert=True)
        Leader = Before[0] if Before else None  # a new leader of the week is announced (not someone beating themselves)
        Top = WeekBest and Score > 0 and (Leader is None or (Leader["id"] != str(user_id) and Score > Leader["score"]))
        return {"score": Score, "coins": Coins, "earned_today": D["earned_today"] + Coins, "cap": CAP,
                "best": max(D["best"], Score), "new_best": Score > D["best"], "week_best": WeekBest,
                "top_of_week": bool(Top), "ranking": await self.Ranking(guild_id, W),
                "balance": await self.eco.Balance(guild_id, user_id)}
