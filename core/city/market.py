"""
The community market (collection city_market): members sell each other plots with their house, furniture and clothes.

- Two ways to sell: a fixed price (the first to pay takes it, the listing lasts FIXED_DAYS) or an auction of 24, 48 or
  72 hours. Each bid raises the last one by at least BID_STEP %, and a bid in the last SNIPE minutes stretches the
  auction to SNIPE minutes from then, so nobody wins by bidding in the last second.
- The coins of a bid are held (taken from the bidder) and given back when someone bids more, so nobody bids with money
  they don't have. The seller can't bid, nor cancel an auction that has bids.
- What's on sale is held too: a plot can't be left, a piece of furniture can't be placed, a garment leaves the
  wardrobe. A cancelled or unsold listing gives everything back.
- LOJI keeps FEE % of every sale (those coins leave the economy). At most MAX_LISTINGS open listings per person, and
  only members who joined the server at least MIN_DAYS ago may sell (to slow down alt accounts).
- A plot is sold with its level and the seller's furniture placed in it. The buyer must be allowed to own it (the same
  rules as buying it from the city).
- Furniture can also go back to the bank, always, for BANK % of what it cost (gifts are worth nothing).
"""

import logging
import math
import uuid
from datetime import timedelta

from pymongo import ReturnDocument

from core.city import avatar as AV
from core.city import furniture as F
from core.city import plan as P
from core.city import rules as R
from core.city.service import Name
from core.economy.constants import TRANSFER
from core.economy.service import InsufficientFunds

logger = logging.getLogger(__name__)

MARKET = "city_market"
FEE = 5  # % of every sale
BANK = 70  # % of a piece of furniture's price the bank pays
BID_STEP = 5  # % a bid must raise the last one
SNIPE = timedelta(minutes=2)
HOURS = (24, 48, 72)  # how long an auction lasts
FIXED_DAYS = 7
MAX_LISTINGS = 5
MIN_DAYS = 7
MIN_PRICE = 10
MAX_PRICE = 10_000_000
KINDS = ("plot", "furniture", "clothes")


def Fee(price: int) -> int:
    return max(1, math.ceil(int(price) * FEE / 100))


def NextBid(listing: dict) -> int:
    """The least the next bid can be."""
    if not listing.get("bidder"):
        return int(listing["price"])
    return int(listing["bid"]) + max(1, math.ceil(int(listing["bid"]) * BID_STEP / 100))


def BankPrice(doc: dict) -> int:
    """What the bank pays for a piece of furniture: BANK % of what it cost (never more than its shop price)."""
    Paid = int(doc.get("price") or 0)
    Shop = int(F.CATALOG.get(doc.get("item"), (0, 0))[1])
    return int(min(Paid, Shop) * BANK // 100) if Paid > 0 else 0


def Public(doc: dict, viewer: int | None = None) -> dict:
    Out = {"id": doc["_id"], "kind": doc["kind"], "item": doc.get("item"), "ref": doc.get("ref"), "name": doc["name"],
           "seller": str(doc["seller"]), "mode": doc["mode"], "price": int(doc["price"]),
           "bid": int(doc.get("bid") or 0), "bids": int(doc.get("bids") or 0),
           "ends_at": R.Aware(doc["ends_at"]).isoformat(), "status": doc["status"], "detail": doc.get("detail") or {},
           "mine": viewer is not None and doc["seller"] == viewer,
           "leading": viewer is not None and doc.get("bidder") == viewer}
    if doc["mode"] == "auction" and doc["status"] == "open":
        Out["next_bid"] = NextBid(doc)
    if doc["status"] != "open":
        Out["final"] = int(doc.get("final") or 0)
        Out["buyer"] = str(doc["buyer"]) if doc.get("buyer") else None
    return Out


class MarketError(R.CityError):
    pass


class Market:
    def __init__(self, db, economy, notify=None):
        """economy: core.economy.service.EconomyService. notify: async (guild_id, user_id, text) -> None, to tell
        someone what happened (a Discord DM); it never raises."""
        self.db = db
        self.eco = economy
        self.col = db[MARKET]
        self.plots = db[R.PLOTS]
        self.items = db[R.ITEMS]
        self.avatars = db["city_avatars"]
        self.notify = notify

    async def Setup(self):
        await self.col.create_index([("guild_id", 1), ("status", 1), ("ends_at", 1)])
        await self.col.create_index([("guild_id", 1), ("seller", 1), ("status", 1)])

    async def Tell(self, guild_id: int, user_id: int, text: str):
        if self.notify and user_id:
            try:
                await self.notify(guild_id, user_id, text)
            except Exception as e:  # a closed DM is not the market's problem
                logger.info(f"[Market] Couldn't tell {user_id}: {e}")

    # ---------------- what's for sale ----------------
    async def List(self, guild_id: int, viewer: int) -> dict:
        await self.Settle(guild_id)
        Open = await self.col.find({"guild_id": guild_id, "status": "open"}).sort("ends_at", 1).to_list(length=None)
        Mine = await self.col.find({"guild_id": guild_id, "seller": viewer, "status": {"$ne": "open"}}) \
            .sort("closed_at", -1).limit(20).to_list(length=None)
        return {"listings": [Public(D, viewer) for D in Open], "history": [Public(D, viewer) for D in Mine]}

    async def Sellable(self, guild_id: int, user_id: int, settings: dict) -> dict:
        """What the member could put on sale: their plots, their stored furniture (with the bank's price) and the
        clothes they own and aren't wearing."""
        Plots = []
        for D in await self.plots.find({"guild_id": guild_id, "user_id": user_id}).to_list(length=None):
            Plot = P.Plot(D["plot"])
            if Plot:
                Plots.append({"ref": D["plot"], "name": Name(Plot), "barrio": Plot["barrio"], "listed": D.get("listed"),
                              "price": int(D.get("price") or 0), "level": int(D.get("level") or 1)})
        Furniture = [{"ref": D["_id"], "item": D["item"], "name": F.CATALOG[D["item"]][0], "listed": D.get("listed"),
                      "bank": BankPrice(D), "price": int(F.CATALOG[D["item"]][1]),
                      "wall": F.CATALOG[D["item"]][2] == "wall"}
                     for D in await self.items.find({"guild_id": guild_id, "user_id": user_id, "home": None}).to_list(length=None)
                     if D["item"] in F.CATALOG]
        Doc = await self.avatars.find_one({"_id": f"{guild_id}:{user_id}"}) or {"look": {}, "owned": []}
        Worn = set((Doc.get("look") or {}).values())
        Clothes = [{"ref": I, "item": I, "name": AV.ITEMS[I][0], "price": AV.ITEMS[I][2], "slot": AV.ITEMS[I][1]}
                   for I in Doc.get("owned") or [] if I in AV.ITEMS and AV.ITEMS[I][3] not in ("inicial", "vibe") and I not in Worn]
        return {"plots": Plots, "furniture": Furniture, "clothes": Clothes}

    # ---------------- selling ----------------
    async def Sell(self, member, body: dict, settings: dict) -> dict:
        G, U = member.guild.id, member.id
        Kind, Ref = str(body.get("kind") or ""), str(body.get("ref") or "")
        Mode = str(body.get("mode") or "fixed")
        try:
            Price = int(body.get("price"))
        except (TypeError, ValueError):
            raise MarketError("Pon un precio.", 400)
        if Kind not in KINDS:
            raise MarketError("Eso no se vende aquí.", 400)
        if Mode not in ("fixed", "auction"):
            raise MarketError("Elige precio fijo o subasta.", 400)
        if not MIN_PRICE <= Price <= MAX_PRICE:
            raise MarketError(f"El precio va de {MIN_PRICE} a {MAX_PRICE:,}.".replace(",", "."), 400)
        Joined = getattr(member, "joined_at", None)
        if Joined and R.Now() - R.Aware(Joined) < timedelta(days=MIN_DAYS):
            raise MarketError(f"Para vender hay que llevar {MIN_DAYS} días en el servidor.", 403)
        if Mode == "auction":
            try:
                Hours = int(body.get("hours") or 24)
            except (TypeError, ValueError):
                Hours = 0
            if Hours not in HOURS:
                raise MarketError("La subasta dura 24, 48 o 72 horas.", 400)
            Ends = R.Now() + timedelta(hours=Hours)
        else:
            Ends = R.Now() + timedelta(days=FIXED_DAYS)
        async with self.eco.Lock(G, U):
            if await self.col.count_documents({"guild_id": G, "seller": U, "status": "open"}) >= MAX_LISTINGS:
                raise MarketError(f"Ya tienes {MAX_LISTINGS} cosas a la venta.", 400)
            Id = uuid.uuid4().hex[:12]
            Item, Name_, Detail = await self.Hold(G, U, Kind, Ref, Id, settings)
            Doc = {"_id": Id, "guild_id": G, "seller": U, "kind": Kind, "ref": Ref, "item": Item, "name": Name_,
                   "detail": Detail, "mode": Mode, "price": Price, "bid": 0, "bidder": None, "bids": 0,
                   "created_at": R.Now(), "ends_at": Ends, "status": "open"}
            await self.col.insert_one(Doc)
        return {"listing": Public(Doc, U)}

    async def Hold(self, G: int, U: int, kind: str, ref: str, listing: str, settings: dict) -> tuple[str, str, dict]:
        """Takes what's being sold out of use. Returns (item id, name, detail)."""
        if kind == "plot":
            Doc = await self.plots.find_one_and_update(
                {"_id": R.Key(G, ref), "user_id": U, "listed": None, "lost_at": None}, {"$set": {"listed": listing}})
            if not Doc:
                Mine = await self.plots.find_one({"_id": R.Key(G, ref), "user_id": U})
                if not Mine:
                    raise MarketError("Esa parcela no es tuya.", 404)
                raise MarketError("Esa parcela ya está a la venta." if Mine.get("listed") else
                                  "No puedes vender una parcela que estás a punto de perder.", 409)
            Plot = P.Plot(ref)
            Pieces = await self.items.count_documents({"guild_id": G, "home": ref, "user_id": U})
            return ref, Name(Plot), {"barrio": Plot["barrio"], "barrio_name": P.BARRIOS[Plot["barrio"]]["name"],
                                     "level": int(Doc.get("level") or 1), "pieces": Pieces}
        if kind == "furniture":
            Doc = await self.items.find_one_and_update(
                {"_id": ref, "guild_id": G, "user_id": U, "home": None, "listed": None}, {"$set": {"listed": listing}})
            if not Doc:
                Mine = await self.items.find_one({"_id": ref, "guild_id": G, "user_id": U})
                if not Mine:
                    raise MarketError("Ese mueble no es tuyo.", 404)
                raise MarketError("Ese mueble ya está a la venta." if Mine.get("listed") else "Guarda el mueble antes de venderlo.", 409)
            return Doc["item"], F.CATALOG[Doc["item"]][0], {"shop": int(F.CATALOG[Doc["item"]][1]), "wall": F.CATALOG[Doc["item"]][2] == "wall"}
        # clothes: the garment leaves the wardrobe while it's on sale
        if ref not in AV.ITEMS or AV.ITEMS[ref][3] in ("inicial", "vibe"):
            raise MarketError("Esa prenda no se puede vender.", 400)
        Key = f"{G}:{U}"
        Look = ((await self.avatars.find_one({"_id": Key})) or {}).get("look") or {}
        if ref in Look.values():
            raise MarketError("Quítate esa prenda antes de venderla.", 409)
        Done = await self.avatars.update_one({"_id": Key, "owned": ref}, {"$pull": {"owned": ref}})
        if not Done.modified_count:
            raise MarketError("Esa prenda no es tuya.", 404)
        return ref, AV.ITEMS[ref][0], {"slot": AV.ITEMS[ref][1], "shop": int(AV.ITEMS[ref][2])}

    async def Release(self, doc: dict, to: int):
        """What was on sale goes to `to` (the buyer, or back to the seller)."""
        G, Ref = doc["guild_id"], doc["ref"]
        if doc["kind"] == "plot":
            Sold = to != doc["seller"]
            Set = {"listed": None, "user_id": to}
            if Sold:
                Set.update({"bought_at": R.Now(), "rent_due": R.Now() + R.WEEK, "unpaid": 0, "lost_at": None,
                            "price": int(doc.get("final") or doc["price"])})
            await self.plots.update_one({"_id": R.Key(G, Ref), "user_id": doc["seller"], "listed": doc["_id"]}, {"$set": Set})
            if Sold:
                # the seller's furniture in it goes with the house; anything else back to its owner's storage
                await self.items.update_many({"guild_id": G, "home": Ref, "user_id": doc["seller"]}, {"$set": {"user_id": to}})
                await self.items.update_many({"guild_id": G, "home": Ref, "user_id": {"$ne": to}},
                                             {"$set": {"home": None, "x": None, "y": None, "rot": None}})
        elif doc["kind"] == "furniture":
            Set = {"listed": None, "user_id": to}
            if to != doc["seller"]:
                Set["price"] = int(doc.get("final") or doc["price"])
            await self.items.update_one({"_id": Ref, "listed": doc["_id"]}, {"$set": Set})
        else:
            await self.avatars.update_one({"_id": f"{G}:{to}"}, {"$addToSet": {"owned": Ref}}, upsert=False)

    async def Cancel(self, member, listing_id: str) -> dict:
        G, U = member.guild.id, member.id
        Doc = await self.col.find_one_and_update(
            {"_id": str(listing_id), "guild_id": G, "seller": U, "status": "open", "bidder": None},
            {"$set": {"status": "cancelled", "closed_at": R.Now()}}, return_document=ReturnDocument.AFTER)
        if not Doc:
            Had = await self.col.find_one({"_id": str(listing_id), "guild_id": G, "seller": U})
            if not Had or Had["status"] != "open":
                raise MarketError("Ese anuncio ya no está.", 404)
            raise MarketError("No puedes retirar una subasta que ya tiene pujas.", 409)
        await self.Release(Doc, U)
        return {"listing": Public(Doc, U)}

    # ---------------- buying ----------------
    async def CanTake(self, G: int, U: int, doc: dict, who: dict, settings: dict):
        """Raises if the member couldn't have it."""
        if doc["seller"] == U:
            raise MarketError("No puedes comprar lo tuyo.", 400)
        if doc["kind"] == "plot":
            Owned = await self.plots.find({"guild_id": G, "user_id": U}).to_list(length=None)
            _, Problem = R.CanBuy(doc["ref"], Owned, who, settings)
            if Problem:
                raise MarketError(Problem, 403)
        elif doc["kind"] == "furniture":
            if await self.items.count_documents({"guild_id": G, "user_id": U}) >= int(R.Merge(settings)["max_items"]):
                raise MarketError(f"Ya tienes el máximo de {R.Merge(settings)['max_items']} muebles.", 400)
        else:
            if await self.avatars.count_documents({"_id": f"{G}:{U}", "owned": doc["ref"]}):
                raise MarketError("Ya tienes esa prenda.", 409)
            if not await self.avatars.count_documents({"_id": f"{G}:{U}"}):
                raise MarketError("Crea tu avatar antes de comprar ropa.", 400)

    async def Buy(self, member, listing_id: str, who: dict, settings: dict) -> dict:
        G, U = member.guild.id, member.id
        Doc = await self.col.find_one({"_id": str(listing_id), "guild_id": G, "status": "open"})
        if not Doc or R.Aware(Doc["ends_at"]) <= R.Now():
            raise MarketError("Ese anuncio ya no está.", 404)
        if Doc["mode"] != "fixed":
            raise MarketError("Esto es una subasta: puja.", 400)
        await self.CanTake(G, U, Doc, who, settings)
        Price = int(Doc["price"])
        async with self.eco.Lock(G, U):
            Taken = await self.col.find_one_and_update(
                {"_id": Doc["_id"], "status": "open"},
                {"$set": {"status": "sold", "buyer": U, "final": Price, "closed_at": R.Now()}}, return_document=ReturnDocument.AFTER)
            if not Taken:
                raise MarketError("Alguien lo compró antes que tú.", 409)
            if not await self.StillThere(Taken):
                await self.col.update_one({"_id": Doc["_id"]}, {"$set": {"status": "cancelled", "buyer": None, "final": None}})
                raise MarketError("Eso ya no está a la venta.", 410)
            try:
                await self.eco.Remove(G, U, Price, f"Mercado: {Doc['name']}", ref=Doc["_id"], kind=TRANSFER)
            except InsufficientFunds as e:
                await self.col.update_one({"_id": Doc["_id"]}, {"$set": {"status": "open", "buyer": None, "final": None, "closed_at": None}})
                raise MarketError(f"No te alcanza: cuesta {Price:,} y tienes {e.balance:,}.".replace(",", "."), 402)
        await self.Pay(Taken)
        await self.Release(Taken, U)
        await self.Tell(G, Doc["seller"], f"🛒 Vendiste **{Doc['name']}** en el mercado por {Price:,} monedas "
                        f"(te llegan {Price - Fee(Price):,} tras la comisión del {FEE} %).".replace(",", "."))
        return {"listing": Public(Taken, U), "balance": await self.eco.Balance(G, U)}

    async def Pay(self, doc: dict):
        """The seller gets the sale minus the fee (the buyer's coins were already taken)."""
        Price = int(doc["final"])
        Gets = Price - Fee(Price)
        if Gets > 0:
            await self.eco.Add(doc["guild_id"], doc["seller"], Gets, f"Mercado: vendiste {doc['name']}", ref=doc["_id"],
                               kind=TRANSFER, extra={"fee": Fee(Price)})

    async def Bid(self, member, listing_id: str, amount, who: dict, settings: dict) -> dict:
        G, U = member.guild.id, member.id
        try:
            Amount = int(amount)
        except (TypeError, ValueError):
            raise MarketError("Pon cuánto pujas.", 400)
        Doc = await self.col.find_one({"_id": str(listing_id), "guild_id": G, "status": "open"})
        if not Doc or R.Aware(Doc["ends_at"]) <= R.Now():
            raise MarketError("Esa subasta ya terminó.", 404)
        if Doc["mode"] != "auction":
            raise MarketError("Esto tiene precio fijo: cómpralo.", 400)
        if Doc.get("bidder") == U:
            raise MarketError("Ya vas ganando.", 409)
        await self.CanTake(G, U, Doc, who, settings)
        Least = NextBid(Doc)
        if Amount < Least:
            raise MarketError(f"La puja mínima es {Least:,}.".replace(",", "."), 400)
        if Amount > MAX_PRICE:
            raise MarketError("Esa puja es demasiado alta.", 400)
        async with self.eco.Lock(G, U):
            try:
                await self.eco.Remove(G, U, Amount, f"Mercado: puja por {Doc['name']}", ref=Doc["_id"], kind=TRANSFER)
            except InsufficientFunds as e:
                raise MarketError(f"No te alcanza: pujas {Amount:,} y tienes {e.balance:,}.".replace(",", "."), 402)
            Now = R.Now()
            Ends = max(R.Aware(Doc["ends_at"]), Now + SNIPE)
            New = await self.col.find_one_and_update(
                {"_id": Doc["_id"], "status": "open", "bid": Doc["bid"], "bidder": Doc.get("bidder"), "ends_at": {"$gt": Now}},
                {"$set": {"bid": Amount, "bidder": U, "ends_at": Ends, "last_bid_at": Now}, "$inc": {"bids": 1}},
                return_document=ReturnDocument.AFTER)
            if not New:
                await self.eco.Add(G, U, Amount, f"Mercado: devolución de tu puja por {Doc['name']}", ref=Doc["_id"], kind=TRANSFER)
                raise MarketError("Alguien pujó a la vez. Mira la nueva puja y vuelve a intentarlo.", 409)
        if Doc.get("bidder"):
            Before = int(Doc["bid"])
            await self.eco.Add(G, Doc["bidder"], Before, f"Mercado: te superaron la puja por {Doc['name']}", ref=Doc["_id"], kind=TRANSFER)
            await self.Tell(G, Doc["bidder"], f"⚠️ Te superaron la puja por **{Doc['name']}** en el mercado "
                            f"(ahora va por {Amount:,}). Te devolvimos tus {Before:,} monedas.".replace(",", "."))
        return {"listing": Public(New, U), "balance": await self.eco.Balance(G, U)}

    # ---------------- the end of a listing ----------------
    async def Settle(self, guild_id: int | None = None) -> int:
        """Closes what has ended: auctions go to their best bid, the rest back to the seller. Returns how many closed."""
        Query = {"status": "open", "ends_at": {"$lte": R.Now()}}
        if guild_id is not None:
            Query["guild_id"] = guild_id
        N = 0
        for Doc in await self.col.find(Query).to_list(length=200):
            Closing = await self.col.find_one_and_update(
                {"_id": Doc["_id"], "status": "open"}, {"$set": {"status": "closing", "closed_at": R.Now()}},
                return_document=ReturnDocument.AFTER)
            if not Closing:
                continue  # someone else is closing it
            try:
                await self.Close(Closing)
                N += 1
            except Exception:
                logger.exception(f"[Market] Couldn't close {Doc['_id']}")
        return N

    async def Close(self, doc: dict):
        G, Seller, Winner = doc["guild_id"], doc["seller"], doc.get("bidder")
        if Winner and doc["kind"] == "clothes" and await self.avatars.count_documents({"_id": f"{G}:{Winner}", "owned": doc["ref"]}):
            Winner = None  # they got the same garment meanwhile: it goes back, and so does their bid
            await self.eco.Add(G, doc["bidder"], int(doc["bid"]), f"Mercado: devolución de tu puja por {doc['name']}", ref=doc["_id"], kind=TRANSFER)
            await self.Tell(G, doc["bidder"], f"Ganaste la subasta de **{doc['name']}**, pero ya tenías esa prenda: te devolvimos tu puja.")
        if Winner and await self.StillThere(doc):
            Price = int(doc["bid"])
            doc = {**doc, "final": Price, "buyer": Winner}
            await self.col.update_one({"_id": doc["_id"]}, {"$set": {"status": "sold", "final": Price, "buyer": Winner}})
            await self.Pay(doc)
            await self.Release(doc, Winner)
            await self.Tell(G, Winner, f"🏆 Ganaste la subasta de **{doc['name']}** por {Price:,} monedas. Ya es tuyo.".replace(",", "."))
            await self.Tell(G, Seller, f"🔨 Tu subasta de **{doc['name']}** terminó: se vendió por {Price:,} monedas "
                            f"(te llegan {Price - Fee(Price):,} tras la comisión del {FEE} %).".replace(",", "."))
            return
        if Winner:  # what was on sale is gone (the plot was lost): the bid goes back
            await self.eco.Add(G, Winner, int(doc["bid"]), f"Mercado: devolución de tu puja por {doc['name']}", ref=doc["_id"], kind=TRANSFER)
            await self.Tell(G, Winner, f"La subasta de **{doc['name']}** se anuló. Te devolvimos tu puja.")
        await self.col.update_one({"_id": doc["_id"]}, {"$set": {"status": "expired"}})
        await self.Release(doc, Seller)
        await self.Tell(G, Seller, f"Tu anuncio de **{doc['name']}** terminó sin venderse. Vuelve a ser tuyo.")

    async def StillThere(self, doc: dict) -> bool:
        """Whether what was on sale is still held for this listing (a plot can be lost to rent meanwhile)."""
        if doc["kind"] == "plot":
            return bool(await self.plots.count_documents({"_id": R.Key(doc["guild_id"], doc["ref"]), "user_id": doc["seller"], "listed": doc["_id"]}))
        if doc["kind"] == "furniture":
            return bool(await self.items.count_documents({"_id": doc["ref"], "listed": doc["_id"]}))
        return True

    async def Drop(self, guild_id: int, plot_id: str):
        """A plot on sale was lost (rent, role, leaving the server): its listing ends, the best bid goes back."""
        Doc = await self.col.find_one_and_update(
            {"guild_id": guild_id, "kind": "plot", "ref": plot_id, "status": "open"},
            {"$set": {"status": "cancelled", "closed_at": R.Now()}}, return_document=ReturnDocument.AFTER)
        if Doc and Doc.get("bidder"):
            await self.eco.Add(guild_id, Doc["bidder"], int(Doc["bid"]), f"Mercado: devolución de tu puja por {Doc['name']}",
                               ref=Doc["_id"], kind=TRANSFER)
            await self.Tell(guild_id, Doc["bidder"], f"La subasta de **{Doc['name']}** se anuló. Te devolvimos tu puja.")

    # ---------------- the bank ----------------
    async def ToBank(self, member, item_id: str) -> dict:
        """Sells a stored piece of furniture to the bank for BANK % of what it cost."""
        G, U = member.guild.id, member.id
        async with self.eco.Lock(G, U):
            Doc = await self.items.find_one_and_delete({"_id": str(item_id), "guild_id": G, "user_id": U, "home": None, "listed": None})
            if not Doc:
                Had = await self.items.find_one({"_id": str(item_id), "guild_id": G, "user_id": U})
                if not Had:
                    raise MarketError("Ese mueble no es tuyo.", 404)
                raise MarketError("Ese mueble está a la venta." if Had.get("listed") else "Guarda el mueble antes de venderlo.", 409)
            Pays = BankPrice(Doc)
            if Pays:
                await self.eco.Add(G, U, Pays, f"Banco: compró tu {F.CATALOG.get(Doc['item'], ('mueble',))[0]}", ref=Doc["_id"])
        return {"paid": Pays, "balance": await self.eco.Balance(G, U)}


def DiscordNotify(bot):
    """notify for Market: a DM from the bot (closed DMs are ignored)."""

    async def Send(guild_id: int, user_id: int, text: str):
        User = bot.get_user(user_id) or await bot.fetch_user(user_id)
        G = bot.get_guild(guild_id)
        await User.send(f"{text}\n-# Mercado de la Ciudad del Sótano{' · ' + G.name if G else ''}")

    return Send
