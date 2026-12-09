"""
The city's database side: buying, leaving, and the sweep that charges rent and frees plots.
Money always moves through core/economy, so balances and the ledger stay as one.
"""

import logging

from pymongo.errors import DuplicateKeyError

from core.city import plan as P
from core.city import rules as R
from core.city import wallet as J
from core.economy.service import InsufficientFunds

logger = logging.getLogger(__name__)


def Name(plot: dict) -> str:
    if plot.get("tower"):
        return f"Penthouse de la Torre {plot['tower']}" if plot["barrio"] == "penthouses" else f"Torre {plot['tower']} · Apto {plot['n']}"
    return f"{P.BARRIOS[plot['barrio']]['name']} #{plot['n']}"


class City:
    def __init__(self, db, economy):
        """economy: core.economy.service.EconomyService."""
        self.db = db
        self.eco = economy
        self.plots = db[R.PLOTS]
        self.messages = db[R.MESSAGES]

    async def Setup(self):
        await self.plots.create_index([("guild_id", 1), ("user_id", 1)])
        await self.plots.create_index([("guild_id", 1), ("rent_due", 1)])
        await self.messages.create_index([("guild_id", 1), ("user_id", 1), ("day", 1)])
        await self.messages.create_index("day", expireAfterSeconds=21 * 86400)

    async def Record(self, guild_id: int, counts: dict[int, int], now=None):
        """Adds messages to today's count of each member: {user_id: messages}."""
        Day = (now or R.Now()).replace(hour=0, minute=0, second=0, microsecond=0)
        for User, N in counts.items():
            await self.messages.update_one(
                {"_id": f"{guild_id}:{User}:{Day.date().isoformat()}"},
                {"$inc": {"n": int(N)}, "$setOnInsert": {"guild_id": guild_id, "user_id": User, "day": Day}}, upsert=True)

    async def Messages(self, guild_id: int, user_id: int, since, until) -> int:
        """Messages counted on the days from `since` up to `until` (UTC days)."""
        From = R.Aware(since).replace(hour=0, minute=0, second=0, microsecond=0)
        Days = await self.messages.find(
            {"guild_id": guild_id, "user_id": user_id, "day": {"$gte": From, "$lt": R.Aware(until)}}).to_list(length=None)
        return sum(int(D.get("n") or 0) for D in Days)

    async def Owned(self, guild_id: int) -> list[dict]:
        return await self.plots.find({"guild_id": guild_id}).to_list(length=None)

    async def Mine(self, guild_id: int, user_id: int) -> list[dict]:
        return await self.plots.find({"guild_id": guild_id, "user_id": user_id}).to_list(length=None)

    async def Buy(self, member, plot_id: str, who: dict, settings: dict) -> dict:
        S = R.Merge(settings)
        if not S["enabled"]:
            raise R.CityError("La ciudad está cerrada por ahora.", 403)
        G, U = member.guild.id, member.id
        async with self.eco.Lock(G, U):
            Plot, Problem = R.CanBuy(plot_id, await self.Mine(G, U), who, S)
            if Problem:
                raise R.CityError(Problem, 403)
            Price = R.Price(S, Plot["barrio"])
            Now = R.Now()
            Doc = {"_id": R.Key(G, Plot["id"]), "guild_id": G, "user_id": U, "plot": Plot["id"], "barrio": Plot["barrio"],
                   "price": Price, "bought_at": Now, "rent_due": Now + R.WEEK, "unpaid": 0, "lost_at": None}
            try:
                await self.plots.insert_one(Doc)
            except DuplicateKeyError:
                raise R.CityError("Alguien compró esa parcela antes que tú.", 409)
            try:
                Wallets = await J.Charge(self.eco, G, U, Price, f"Ciudad: compra de {Name(Plot)}", ref=Plot["id"])
            except InsufficientFunds as e:
                await self.plots.delete_one({"_id": Doc["_id"], "user_id": U})
                raise R.CityError(J.Short(Price, e), 402)
            except Exception:
                await self.plots.delete_one({"_id": Doc["_id"], "user_id": U})
                raise
        return {"plot": Plot, "price": Price, **Wallets}

    async def Leave(self, member, plot_id: str, settings: dict) -> dict:
        G, U = member.guild.id, member.id
        async with self.eco.Lock(G, U):
            Doc = await self.plots.find_one_and_delete({"_id": R.Key(G, str(plot_id)), "user_id": U, "listed": None})
            if not Doc:
                if await self.plots.count_documents({"_id": R.Key(G, str(plot_id)), "user_id": U}):
                    raise R.CityError("Esa parcela está a la venta en el mercado: retira el anuncio antes de dejarla.", 409)
                raise R.CityError("Esa parcela no es tuya.", 404)
            await self.Evict(G, Doc["plot"])
            Back = R.Refund(settings, Doc.get("price", 0))
            Plot = P.Plot(Doc["plot"]) or {"barrio": Doc["barrio"], "n": "?"}
            Wallets = await J.Give(self.eco, G, U, Back, f"Ciudad: dejaste {Name(Plot)}", ref=Doc["plot"])
        return {"refund": Back, **Wallets}

    async def Evict(self, guild_id: int, plot_id: str):
        """The furniture in a plot goes back to its owners' storage."""
        await self.db[R.ITEMS].update_many({"guild_id": guild_id, "home": plot_id}, {"$set": {"home": None, "x": None, "y": None, "rot": None}})

    async def Release(self, doc: dict, why: str):
        from core.city.market import Market

        await self.plots.delete_one({"_id": doc["_id"], "user_id": doc["user_id"]})
        await self.Evict(doc["guild_id"], doc["plot"])
        if doc.get("listed"):  # it was on sale: the listing ends and the best bid goes back
            await Market(self.db, self.eco).Drop(doc["guild_id"], doc["plot"])
        logger.info(f"[City] {doc['plot']} of {doc['user_id']} is free again ({why})")

    async def Sweep(self, guild_id: int, settings: dict, member, who, messages=None) -> list[tuple[dict, str]]:
        """Grace for lost roles, then rent. member(user_id) -> member, None (gone) or False (Discord couldn't say: skip);
        who(member) -> dict for rules.Qualifies;
        messages(user_id, since, until) -> int (defaults to the counts kept by Record). Returns the plots that were lost, with why."""
        S = R.Merge(settings)
        Now = R.Now()
        messages = messages or (lambda U, A, B: self.Messages(guild_id, U, A, B))
        Lost: list[tuple[dict, str]] = []
        for Doc in await self.Owned(guild_id):
            M = await member(Doc["user_id"])
            if M is False:
                continue
            Ok = M is not None and R.Qualifies(Doc["barrio"], who(M), S) is None
            Step = R.GraceStep(Doc, Ok, S, Now)
            if Step == "lose":
                await self.Release(Doc, "left" if M is None else "role")
                Lost.append((Doc, "left" if M is None else "role"))
                continue
            if Step == "start":
                await self.plots.update_one({"_id": Doc["_id"]}, {"$set": {"lost_at": Now}})
            elif Step == "ok" and Doc.get("lost_at"):
                await self.plots.update_one({"_id": Doc["_id"]}, {"$set": {"lost_at": None}})
            Due = R.Aware(Doc.get("rent_due"))
            if not Due or Due > Now or M is None:
                continue
            Next = {"rent_due": Due + R.WEEK}
            if R.Active(await messages(Doc["user_id"], Due - R.WEEK, Due), S):
                await self.plots.update_one({"_id": Doc["_id"]}, {"$set": {**Next, "unpaid": 0}})
                continue
            Rent = R.Rent(S, Doc["barrio"])
            Plot = P.Plot(Doc["plot"]) or {"barrio": Doc["barrio"], "n": "?"}
            try:
                if Rent:
                    await self.eco.Remove(guild_id, Doc["user_id"], Rent, f"Ciudad: renta de {Name(Plot)}", ref=Doc["plot"])
                await self.plots.update_one({"_id": Doc["_id"]}, {"$set": {**Next, "unpaid": 0}})
            except InsufficientFunds:
                Unpaid, Lose = R.AfterUnpaid(Doc, S)
                if Lose:
                    await self.Release(Doc, "rent")
                    Lost.append((Doc, "rent"))
                else:
                    await self.plots.update_one({"_id": Doc["_id"]}, {"$set": {**Next, "unpaid": Unpaid}})
        return Lost


def Who(member, sections: dict) -> dict:
    """What the rules need to know about a member. sections: the community config (Store().Get)."""
    from core import vip

    Roles = [R.id for R in getattr(member, "roles", []) or []]
    Vip = sections.get("vip") or {}
    Tier = vip.Highest(Roles, Vip)
    return {
        "roles": Roles,
        "level_roles": (sections.get("levels") or {}).get("roles") or [],
        # Estrella and Leyenda count as boosters, like for the rest of the booster perks.
        "booster": getattr(member, "premium_since", None) is not None or bool(Tier and vip.TIERS[Tier]["booster"]),
        "vip": Tier,
    }


_city: City | None = None


def Service() -> City:
    """The one City, shared by the cog and the website."""
    global _city
    if _city is None:
        from core.economy.registry import Eco

        Eco_ = Eco()
        _city = City(Eco_.economy.db, Eco_.economy)
    return _city
