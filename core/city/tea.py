"""
La Casa de té (a room of the Plaza): Xiao Yue serves teas at her bar. A tea is a little cosmetic: for an hour you walk
around with the cup in your hand, and everyone in the Plaza sees it (the live room hears about it from the Worker,
see web/worker/plaza.js, PlazaTea).
"""

import time

from core.city import wallet as J
from core.city.rules import CityError
from core.economy.service import InsufficientFunds

COLLECTION = "plaza_tea"
PRICE = 60
MINUTES = 60

# id: (name, what Xiao Yue says about it). The page draws each cup (its colour) from the id.
TEAS = {
    "jazmin": ("Té de jazmín", "Suave y con flores. El de siempre, el que nunca falla."),
    "oolong": ("Oolong", "Medio tostado, medio verde. Como tú un lunes por la mañana."),
    "matcha": ("Matcha", "Verde, espeso y con energía para tres partidas seguidas."),
    "boba": ("Té con perlas", "Frío, dulce y con perlas de tapioca. El favorito de las tardes."),
    "crisantemo": ("Crisantemo", "Dorado y tranquilo. Dicen que da buena suerte… no prometo nada."),
    "puer": ("Pu-erh", "Oscuro e intenso. Solo para valientes."),
}


def Menu() -> list[dict]:
    return [{"id": Id, "name": Name, "line": Line} for Id, (Name, Line) in TEAS.items()]


class TeaHouse:
    def __init__(self, db, economy, clock=time.time):
        self.col = db[COLLECTION]
        self.eco = economy
        self.clock = clock

    async def Current(self, guild_id: int, user_id: int) -> dict | None:
        """The tea in your hand: {id, until (ms)}, or None."""
        D = await self.col.find_one({"_id": f"{guild_id}:{user_id}"})
        Now = int(self.clock() * 1000)
        if not D or D.get("tea") not in TEAS or int(D.get("until") or 0) <= Now:
            return None
        return {"id": D["tea"], "until": int(D["until"])}

    async def State(self, guild_id: int, user_id: int) -> dict:
        D = await self.col.find_one({"_id": f"{guild_id}:{user_id}"}) or {}
        return {"teas": Menu(), "price": PRICE, "minutes": MINUTES, "current": await self.Current(guild_id, user_id),
                "drunk": int(D.get("drunk", 0)), "balance": await self.eco.Balance(guild_id, user_id)}

    async def Buy(self, guild_id: int, user_id: int, tea_id) -> dict:
        if tea_id not in TEAS:
            raise CityError("Ese té no está en la carta.", 400)
        async with self.eco.Lock(guild_id, user_id):
            try:
                Wallets = await J.Charge(self.eco, guild_id, user_id, PRICE, f"Casa de té: {TEAS[tea_id][0]}", ref="tea")
            except InsufficientFunds as e:
                raise CityError(J.Short(PRICE, e), 402)
            Until = int(self.clock() * 1000) + MINUTES * 60_000
            await self.col.update_one(
                {"_id": f"{guild_id}:{user_id}"},
                {"$set": {"tea": tea_id, "until": Until}, "$inc": {"drunk": 1},
                 "$setOnInsert": {"guild_id": guild_id, "user_id": user_id}},
                upsert=True)
        return {"id": str(user_id), "tea": {"id": tea_id, "until": Until}, "name": TEAS[tea_id][0], **Wallets}
