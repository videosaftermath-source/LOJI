"""The community market (core/city/market.py and /api/market): fixed prices, auctions, the bank."""

from datetime import datetime, timedelta, timezone

from core.city import market as MK
from core.city import rules as R
from core.city.home import Homes
from core.city.market import Market
from core.city.service import City, Who
from core.city.wardrobe import Wardrobe
from core.economy.constants import USERS
from core.economy.service import EconomyService
from tests.city.test_city import G, Balance, Due, Member, Rich, Run, Sections, Sweep, Web
from tests.economy.fakes import DB


def Setup():
    db = DB()
    eco = EconomyService(db)
    Told = []

    async def Notify(guild, user, text):
        Told.append((user, text))

    M = Market(db, eco, notify=Notify)
    for U in (1, 2, 3):
        Rich(db, U, 50_000)
    return db, eco, M, Told


def Me(uid):
    return Who(Member(uid), Sections())


def Raises(coro, status):
    try:
        Run(coro)
    except R.CityError as e:
        assert e.status == status, (e.status, str(e))
        return str(e)
    raise AssertionError("it should have failed")


def Sell(M, uid, **body):
    return Run(M.Sell(Member(uid), body, {}))["listing"]


def End(db, listing_id):
    db.db[MK.MARKET].update_one({"_id": listing_id}, {"$set": {"ends_at": datetime.now(timezone.utc) - timedelta(seconds=1)}})


# ---------------- rules ----------------
def test_fee_bids_and_bank_price():
    assert MK.Fee(1000) == 50 and MK.Fee(10) == 1 and MK.Fee(21) == 2
    assert MK.NextBid({"price": 500, "bid": 0, "bidder": None}) == 500
    assert MK.NextBid({"price": 500, "bid": 1000, "bidder": 2}) == 1050
    assert MK.BankPrice({"item": "cama", "price": 1200}) == 840
    assert MK.BankPrice({"item": "cama", "price": 0}) == 0  # a gift is worth nothing
    assert MK.BankPrice({"item": "cama", "price": 9_000}) == 840  # bought on the market dearer: the shop price counts


# ---------------- furniture, fixed price ----------------
def test_furniture_sells_at_a_fixed_price_and_loji_keeps_the_fee():
    db, eco, M, Told = Setup()
    H = Homes(db, eco)
    Bed = Run(H.Buy(G, 1, "cama", {}))["item"]["id"]
    L = Sell(M, 1, kind="furniture", ref=Bed, mode="fixed", price=2000)
    assert L["name"] and L["mode"] == "fixed" and L["mine"]
    assert Run(H.Storage(G, 1)) == []  # held while it's on sale
    Raises(M.Buy(Member(1), L["id"], Me(1), {}), 400)  # not your own
    Out = Run(M.Buy(Member(2), L["id"], Me(2), {}))
    assert Out["balance"] == 48_000 and Balance(db, 1) == 50_000 - 1200 + 1900
    Item = db.db[R.ITEMS].find_one({"_id": Bed})
    assert Item["user_id"] == 2 and Item["listed"] is None and Item["price"] == 2000
    assert Told and Told[0][0] == 1
    Raises(M.Buy(Member(3), L["id"], Me(3), {}), 404)  # gone


def test_buy_without_money_leaves_it_on_sale():
    db, eco, M, _ = Setup()
    Bed = Run(Homes(db, eco).Buy(G, 1, "cama", {}))["item"]["id"]
    L = Sell(M, 1, kind="furniture", ref=Bed, mode="fixed", price=60_000)
    Raises(M.Buy(Member(2), L["id"], Me(2), {}), 402)
    assert db.db[MK.MARKET].find_one({"_id": L["id"]})["status"] == "open" and Balance(db, 2) == 50_000


def test_selling_rules():
    db, eco, M, _ = Setup()
    H = Homes(db, eco)
    Raises(M.Sell(Member(1), {"kind": "furniture", "ref": "nope", "mode": "fixed", "price": 100}, {}), 404)
    Bed = Run(H.Buy(G, 1, "cama", {}))["item"]["id"]
    Raises(M.Sell(Member(1), {"kind": "furniture", "ref": Bed, "mode": "fixed", "price": 5}, {}), 400)
    Raises(M.Sell(Member(1), {"kind": "furniture", "ref": Bed, "mode": "auction", "price": 100, "hours": 12}, {}), 400)
    New = Member(1)
    New.joined_at = datetime.now(timezone.utc) - timedelta(days=2)
    assert "7 días" in Raises(M.Sell(New, {"kind": "furniture", "ref": Bed, "mode": "fixed", "price": 100}, {}), 403)
    Sell(M, 1, kind="furniture", ref=Bed, mode="fixed", price=100)
    Raises(M.Sell(Member(1), {"kind": "furniture", "ref": Bed, "mode": "fixed", "price": 100}, {}), 409)
    for _ in range(4):
        Sell(M, 1, kind="furniture", ref=Run(H.Buy(G, 1, "silla", {}))["item"]["id"], mode="fixed", price=100)
    Extra = Run(H.Buy(G, 1, "silla", {}))["item"]["id"]
    assert "5 cosas" in Raises(M.Sell(Member(1), {"kind": "furniture", "ref": Extra, "mode": "fixed", "price": 100}, {}), 400)


def test_listed_furniture_cant_be_placed_and_cancel_gives_it_back():
    db, eco, M, _ = Setup()
    C = City(db, eco)
    H = Homes(db, eco)
    Run(C.Buy(Member(1), "xicheng-1", Me(1), {}))
    Bed = Run(H.Buy(G, 1, "cama", {}))["item"]["id"]
    L = Sell(M, 1, kind="furniture", ref=Bed, mode="fixed", price=100)
    Raises(H.Place(G, 1, Bed, "xicheng-1", 0, 0, 0, {}), 409)
    Raises(M.ToBank(Member(1), Bed), 409)
    Raises(M.Cancel(Member(2), L["id"]), 404)
    Run(M.Cancel(Member(1), L["id"]))
    assert [I["id"] for I in Run(H.Storage(G, 1))] == [Bed]
    Run(H.Place(G, 1, Bed, "xicheng-1", 0, 0, 0, {}))


# ---------------- auctions ----------------
def test_auction_holds_bids_refunds_the_outbid_and_pays_the_seller():
    db, eco, M, Told = Setup()
    Bed = Run(Homes(db, eco).Buy(G, 1, "cama", {}))["item"]["id"]
    L = Sell(M, 1, kind="furniture", ref=Bed, mode="auction", price=1000, hours=24)
    Raises(M.Buy(Member(2), L["id"], Me(2), {}), 400)  # auctions take bids
    Raises(M.Bid(Member(2), L["id"], 999, Me(2), {}), 400)
    Run(M.Bid(Member(2), L["id"], 1000, Me(2), {}))
    assert Balance(db, 2) == 49_000  # held
    Raises(M.Bid(Member(2), L["id"], 2000, Me(2), {}), 409)  # already winning
    Raises(M.Bid(Member(3), L["id"], 1049, Me(3), {}), 400)  # +5 %
    Raises(M.Cancel(Member(1), L["id"]), 409)  # it has bids
    Run(M.Bid(Member(3), L["id"], 1050, Me(3), {}))
    assert Balance(db, 2) == 50_000 and Balance(db, 3) == 48_950
    assert Told[-1][0] == 2  # told they were outbid
    End(db, L["id"])
    assert Run(M.Settle()) == 1
    assert db.db[R.ITEMS].find_one({"_id": Bed})["user_id"] == 3
    assert Balance(db, 1) == 50_000 - 1200 + 1050 - 53
    Doc = db.db[MK.MARKET].find_one({"_id": L["id"]})
    assert Doc["status"] == "sold" and Doc["final"] == 1050 and Doc["buyer"] == 3
    assert {U for U, _ in Told[-2:]} == {1, 3}
    assert Run(M.Settle()) == 0


def test_a_late_bid_stretches_the_auction():
    db, eco, M, _ = Setup()
    Bed = Run(Homes(db, eco).Buy(G, 1, "cama", {}))["item"]["id"]
    L = Sell(M, 1, kind="furniture", ref=Bed, mode="auction", price=100, hours=24)
    Soon = datetime.now(timezone.utc) + timedelta(seconds=30)
    db.db[MK.MARKET].update_one({"_id": L["id"]}, {"$set": {"ends_at": Soon}})
    Run(M.Bid(Member(2), L["id"], 100, Me(2), {}))
    Ends = R.Aware(db.db[MK.MARKET].find_one({"_id": L["id"]})["ends_at"])
    assert Ends >= datetime.now(timezone.utc) + timedelta(seconds=110)


def test_an_auction_without_bids_goes_back():
    db, eco, M, Told = Setup()
    H = Homes(db, eco)
    Bed = Run(H.Buy(G, 1, "cama", {}))["item"]["id"]
    L = Sell(M, 1, kind="furniture", ref=Bed, mode="auction", price=100, hours=48)
    End(db, L["id"])
    Data = Run(M.List(G, 1))  # listing the market settles it too
    assert Data["listings"] == [] and Data["history"][0]["status"] == "expired"
    assert [I["id"] for I in Run(H.Storage(G, 1))] == [Bed] and Told[-1][0] == 1


# ---------------- plots ----------------
def test_a_plot_sells_with_its_level_and_furniture():
    db, eco, M, _ = Setup()
    C = City(db, eco)
    H = Homes(db, eco)
    Run(C.Buy(Member(1), "xicheng-1", Me(1), {}))
    Bed = Run(H.Buy(G, 1, "cama", {}))["item"]["id"]
    Run(H.Place(G, 1, Bed, "xicheng-1", 0, 0, 0, {}))
    L = Sell(M, 1, kind="plot", ref="xicheng-1", mode="fixed", price=9000)
    assert L["detail"]["pieces"] == 1 and L["detail"]["barrio"] == "xicheng"
    Raises(C.Leave(Member(1), "xicheng-1", {}), 409)  # can't leave it while it's on sale
    Run(M.Buy(Member(2), L["id"], Me(2), {}))
    Plot = db.db[R.PLOTS].find_one({"_id": f"{G}:xicheng-1"})
    assert Plot["user_id"] == 2 and Plot["listed"] is None and Plot["price"] == 9000
    assert db.db[R.ITEMS].find_one({"_id": Bed})["user_id"] == 2
    assert Balance(db, 2) == 41_000


def test_the_buyer_must_be_allowed_to_own_the_plot():
    db, eco, M, _ = Setup()
    C = City(db, eco)
    Run(C.Buy(Member(1), "xicheng-1", Me(1), {}))
    Run(C.Buy(Member(2), "xicheng-2", Me(2), {}))
    L = Sell(M, 1, kind="plot", ref="xicheng-1", mode="fixed", price=9000)
    Raises(M.Buy(Member(2), L["id"], Me(2), {}), 403)  # already has a house


def test_losing_a_plot_on_sale_ends_the_auction_and_returns_the_bid():
    db, eco, M, _ = Setup()
    C = City(db, eco)
    db.db[USERS].update_one({"user_id": 1}, {"$set": {"balance": 3000}})
    Run(C.Buy(Member(1), "xicheng-1", Me(1), {}))
    L = Sell(M, 1, kind="plot", ref="xicheng-1", mode="auction", price=500, hours=24)
    Run(M.Bid(Member(2), L["id"], 500, Me(2), {}))
    for _ in range(2):
        Due(db, "xicheng-1")
        Sweep(db, C, {1: Member(1)})
    assert db.db[R.PLOTS].count_documents({}) == 0
    assert db.db[MK.MARKET].find_one({"_id": L["id"]})["status"] == "cancelled" and Balance(db, 2) == 50_000


# ---------------- clothes ----------------
def test_clothes_change_wardrobe():
    db, eco, M, _ = Setup()
    W = Wardrobe(db, eco)
    Run(W.Get(G, 1))
    Run(W.Buy(G, 1, "chaqueta-tang", False))
    Run(W.SetLook(G, 1, {"top": "chaqueta-tang"}, False))
    Raises(M.Sell(Member(1), {"kind": "clothes", "ref": "chaqueta-tang", "mode": "fixed", "price": 100}, {}), 409)  # worn
    Starter = next(I for I in Run(W.Get(G, 1))["owned"] if I != "chaqueta-tang" and MK.AV.ITEMS[I][1] == "top")
    Run(W.SetLook(G, 1, {"top": Starter}, False))
    Raises(M.Sell(Member(1), {"kind": "clothes", "ref": Run(W.Get(G, 1))["look"]["shoes"], "mode": "fixed", "price": 100}, {}), 400)
    assert [C["ref"] for C in Run(M.Sellable(G, 1, {}))["clothes"]] == ["chaqueta-tang"]
    L = Sell(M, 1, kind="clothes", ref="chaqueta-tang", mode="fixed", price=3000)
    assert "chaqueta-tang" not in Run(W.Get(G, 1))["owned"]
    Raises(M.Buy(Member(2), L["id"], Me(2), {}), 400)  # no avatar yet
    Run(W.Get(G, 2))
    Run(M.Buy(Member(2), L["id"], Me(2), {}))
    assert "chaqueta-tang" in Run(W.Get(G, 2))["owned"] and "chaqueta-tang" not in Run(W.Get(G, 1))["owned"]


# ---------------- the bank ----------------
def test_the_bank_buys_stored_furniture_at_70():
    db, eco, M, _ = Setup()
    H = Homes(db, eco)
    Bed = Run(H.Buy(G, 1, "cama", {}))["item"]["id"]
    Out = Run(M.ToBank(Member(1), Bed))
    assert Out == {"paid": 840, "balance": 50_000 - 1200 + 840}
    assert db.db[R.ITEMS].count_documents({}) == 0
    Raises(M.ToBank(Member(1), Bed), 404)


# ---------------- website ----------------
def test_website_market():
    client, db = Web()
    Rich(db, 1, 50_000)
    Rich(db, 2, 50_000)
    db_eco = EconomyService(db)
    client.city.market = Market(db, db_eco)
    Bed = Run(Homes(db, db_eco).Buy(G, 1, "cama", {}))["item"]["id"]
    D = client.get("/api/market").json()
    assert D["can_sell"] and D["rules"]["fee"] == 5 and D["sellable"]["furniture"][0]["bank"] == 840 and D["balance"] == 48_800
    R_ = client.post("/api/market/sell", json={"kind": "furniture", "ref": Bed, "mode": "auction", "price": 100, "hours": 72})
    assert R_.status_code == 200, R_.text
    D = client.get("/api/market").json()
    assert len(D["listings"]) == 1 and D["listings"][0]["mine"] and D["people"]["1"]["name"] == "user1"
    other, _ = Web(user_id=2, share=client)
    assert other.post("/api/market/bid", json={"id": D["listings"][0]["id"], "amount": 50}).status_code == 400
    assert other.post("/api/market/bid", json={"id": D["listings"][0]["id"], "amount": 100}).json()["balance"] == 49_900
    assert client.post("/api/market/nope", json={}).status_code == 404
