"""
The endless mode of the ramen stall and Atrapabolsas: the same game with no end but your mistakes (or your lives).
It pays RATE of the normal mode (30% less), up to the same daily limit, and its score (bowls served, sacks put on the
shelf) makes the weekly ranking of each game. The normal mode has no ranking: a full shift or game is the most anyone
can do, so only the endless mode tells who plays best.
"""

import time
from datetime import datetime

RATE = 0.7
TOP = 10
COLLECTION = "plaza_endless_week"


def Week(day: str) -> str:
    Y, W, _ = datetime.fromisoformat(day).isocalendar()
    return f"{Y}-W{W:02d}"


def Pay(coins: int) -> int:
    return int(coins * RATE)


class Board:
    """The weekly ranking of one game's endless mode (one document per member and week)."""

    def __init__(self, db, game: str):
        self.col = db[COLLECTION]
        self.game = game

    def Key(self, guild_id: int, week: str, user_id: int) -> str:
        return f"{self.game}:{guild_id}:{week}:{user_id}"

    async def Ranking(self, guild_id: int, week: str) -> list:
        Rows = await self.col.find({"game": self.game, "guild_id": guild_id, "week": week}) \
            .sort([("score", -1), ("at", 1)]).limit(TOP).to_list(TOP)
        return [{"id": str(R["user_id"]), "name": R.get("name") or "?", "avatar": R.get("avatar"), "score": int(R["score"])}
                for R in Rows]

    async def Mine(self, guild_id: int, week: str, user_id: int) -> int:
        return int((await self.col.find_one({"_id": self.Key(guild_id, week, user_id)}) or {}).get("score", 0))

    async def Add(self, guild_id: int, week: str, user_id: int, score: int, name=None, avatar=None) -> dict:
        """Puts a score in; {"week_best", "top_of_week" (a new leader, not someone beating themselves), "ranking"}."""
        Before = await self.Ranking(guild_id, week)
        Better = score > 0 and score > await self.Mine(guild_id, week, user_id)
        if Better:
            await self.col.update_one(
                {"_id": self.Key(guild_id, week, user_id)},
                {"$set": {"game": self.game, "guild_id": guild_id, "week": week, "user_id": user_id, "score": score,
                          "at": time.time(), "name": name, "avatar": avatar}},
                upsert=True)
        Leader = Before[0] if Before else None
        Top = Better and (Leader is None or (Leader["id"] != str(user_id) and score > Leader["score"]))
        return {"week_best": Better, "top_of_week": bool(Top),
                "ranking": await self.Ranking(guild_id, week) if Better else Before}
