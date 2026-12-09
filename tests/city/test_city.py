import os

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

import pytest
from fastapi.testclient import TestClient

from core import levels as L
from core.city import plan as P
from core.city import render as Render
from core.city import rules as R
from core.city.service import City, Who
from core.economy.constants import LEDGER, USERS
from core.economy.service import EconomyService
from core.web.app import SECRET_HEADER, Backend, CreateApp
from core.web.city import WebCity
from core.web.settings import WebSettings
from tests.economy.fakes import DB
from tests.web.test_app import SECRET, Avatar, Login, OAuth

G = 1
ASENTADO, VETERANO, NOVATO, LEYENDA = 1396677893672800257, 50, 40, 303
LEVELS = [{"role": NOVATO, "xp": 10}, {"role": ASENTADO, "xp": 500}, {"role": VETERANO, "xp": 5000}]


def Member(id, roles=(), booster=False):
    return NS(id=id, display_name=f"user{id}", display_avatar=Avatar(), roles=[NS(id=r) for r in roles],
              premium_since=datetime.now(timezone.utc) if booster else None, guild=NS(id=G),
              guild_permissions=NS(administrator=False), top_role=NS(position=0), joined_at=None, created_at=None)


def Sections(city=None):
    return {"city": R.Merge(city), "levels": {"roles": LEVELS}, "vip": {"role_leyenda": LEYENDA}}


def Run(coro):
    return asyncio.run(coro)


def Rich(db, uid, balance=20_000, last_active=None):
    db.db[USERS].insert_one({"guild_id": G, "user_id": uid, "balance": balance, "last_active": last_active})


def Balance(db, uid):
    return db.db[USERS].find_one({"guild_id": G, "user_id": uid})["balance"]


# ---------------- plan ----------------
def test_the_plan_has_316_plots_as_approved():
    assert len(P.Plots()) == 316
    assert P.Counts() == {"hutongs": 83, "gulou": 50, "sanlitun": 10, "xicheng": 30, "dongcheng": 32, "fengtai": 57, "guomao": 54}
    assert len({X["id"] for X in P.Plots()}) == 316


def test_plots_never_overlap_roads_or_each_other():
    Plots = P.Plots()
    for X in Plots:
        assert not any(P.Overlaps(X["x"], X["y"], X["size"], X["size"], Rc) for Rc in P.RESERVED)
    for i, A in enumerate(Plots):
        for B in Plots[i + 1:]:
            assert not P.Overlaps(A["x"], A["y"], A["size"], A["size"], (B["x"], B["y"], B["size"], B["size"]))


def test_barrios_follow_the_map():
    assert P.BarrioAt(50, 10) == "gulou" and P.BarrioAt(80, 10) == "sanlitun" and P.BarrioAt(30, 30) == "hutongs"
    assert P.BarrioAt(10, 30) == "xicheng" and P.BarrioAt(90, 30) == "dongcheng"
    assert P.BarrioAt(10, 80) == "fengtai" and P.BarrioAt(90, 80) == "guomao" and P.BarrioAt(-5, 50) is None


# ---------------- rules ----------------
def test_who_can_live_where():
    Nobody = Who(Member(1, [NOVATO]), Sections())
    assert R.Qualifies("xicheng", Nobody, {}) is None
    assert R.Qualifies("hutongs", Nobody, {}) == "level"
    assert R.Qualifies("gulou", Nobody, {}) == "booster" and R.Qualifies("sanlitun", Nobody, {}) == "vip"
    assert R.Qualifies("hutongs", Who(Member(1, [ASENTADO]), Sections()), {}) is None
    assert R.Qualifies("hutongs", Who(Member(1, [VETERANO]), Sections()), {}) is None  # a higher level counts
    assert R.Qualifies("gulou", Who(Member(1, booster=True), Sections()), {}) is None
    Leyenda = Who(Member(1, [LEYENDA]), Sections())
    assert R.Qualifies("sanlitun", Leyenda, {}) is None and R.Qualifies("gulou", Leyenda, {}) is None  # Leyenda counts as booster


def test_one_house_two_for_boosters_plus_one_booster_plot():
    Booster = Who(Member(1, booster=True), Sections())
    Home = [{"barrio": "xicheng"}]
    assert R.CanBuy("guomao-1", Home, Who(Member(2), Sections()), {})[1].startswith("Ya tienes casa")
    assert R.CanBuy("guomao-1", Home, Booster, {})[1] is None  # a booster's second house
    assert R.CanBuy("guomao-2", Home + [{"barrio": "guomao"}], Booster, {})[1] == "Ya tienes tus 2 casas."
    assert R.CanBuy("gulou-1", Home, Booster, {})[1] is None
    assert R.CanBuy("gulou-2", Home + [{"barrio": "gulou"}], Booster, {})[1] == "Ya tienes una parcela de booster."
    with pytest.raises(R.CityError):
        R.CanBuy("nope-1", [], Booster, {})


def test_rent_and_grace_math():
    S = R.Merge({})
    assert R.Rent(S, "xicheng") == 1500 and R.Refund(S, 3000) == 2619 and R.SellBack(1000) == (873, 27)
    Now = R.Now()
    assert R.Active(200, S) and not R.Active(199, S) and not R.Active(None, S)
    assert R.GraceStep({}, True, S, Now) == "ok" and R.GraceStep({}, False, S, Now) == "start"
    assert R.GraceStep({"lost_at": Now - timedelta(hours=23)}, False, S, Now) == "wait"
    assert R.GraceStep({"lost_at": Now - timedelta(hours=24, minutes=1)}, False, S, Now) == "lose"
    assert R.AfterUnpaid({"unpaid": 0}, S) == (1, False) and R.AfterUnpaid({"unpaid": 1}, S) == (2, True)


# ---------------- service ----------------
def Service():
    db = DB()
    return db, City(db, EconomyService(db))


def test_buy_charges_and_claims_the_plot():
    db, C = Service()
    Rich(db, 1)
    M = Member(1)
    Out = Run(C.Buy(M, "xicheng-3", Who(M, Sections()), {}))
    assert Out["price"] == 3000 and Balance(db, 1) == 17_000
    assert db.db[R.PLOTS].find_one({"_id": "1:xicheng-3"})["user_id"] == 1
    assert db.db[LEDGER].find_one({"user_id": 1})["reason"] == "Ciudad: compra de Xicheng #3"
    Rich(db, 2)
    with pytest.raises(R.CityError, match="antes que tú"):
        Run(C.Buy(Member(2), "xicheng-3", Who(Member(2), Sections()), {}))
    assert Balance(db, 2) == 20_000


def test_buy_without_money_leaves_the_plot_free():
    db, C = Service()
    Rich(db, 1, balance=100)
    with pytest.raises(R.CityError, match="No te alcanza"):
        Run(C.Buy(Member(1), "xicheng-3", Who(Member(1), Sections()), {}))
    assert db.db[R.PLOTS].count_documents({}) == 0 and Balance(db, 1) == 100


def test_two_buys_at_once_only_one_house():
    db, C = Service()
    Rich(db, 1)
    M = Member(1)

    async def Both():
        return await asyncio.gather(C.Buy(M, "xicheng-1", Who(M, Sections()), {}), C.Buy(M, "guomao-1", Who(M, Sections()), {}),
                                    return_exceptions=True)

    Results = Run(Both())
    assert sum(isinstance(X, R.CityError) for X in Results) == 1
    assert db.db[R.PLOTS].count_documents({"user_id": 1}) == 1 and Balance(db, 1) == 17_000


def test_leave_gives_90_percent_minus_tax_back():
    db, C = Service()
    Rich(db, 1)
    Run(C.Buy(Member(1), "xicheng-3", Who(Member(1), Sections()), {}))
    Out = Run(C.Leave(Member(1), "xicheng-3", {}))
    assert Out == {"refund": 2619, "balance": 19_619}  # 90 % of 3.000 = 2.700, minus 3 % (81)
    with pytest.raises(R.CityError):
        Run(C.Leave(Member(1), "xicheng-3", {}))


def Due(db, plot, **extra):
    db.db[R.PLOTS].update_one({"_id": f"{G}:{plot}"}, {"$set": {"rent_due": datetime.now(timezone.utc) - timedelta(minutes=1), **extra}})


def Sweep(db, C, members):
    async def member(uid):
        return members.get(uid)

    return Run(C.Sweep(G, {}, member, lambda M: Who(M, Sections())))


def test_rent_is_free_for_active_members_and_charged_otherwise():
    db, C = Service()
    Rich(db, 1)
    Rich(db, 2)
    for U in (1, 2):
        Run(C.Buy(Member(U), f"xicheng-{U}", Who(Member(U), Sections()), {}))
        Due(db, f"xicheng-{U}")
    Run(C.Record(G, {1: 150, 2: 120}, datetime.now(timezone.utc) - timedelta(days=2)))
    Run(C.Record(G, {1: 50}))
    Run(C.Record(G, {2: 500}, datetime.now(timezone.utc) - timedelta(days=9)))  # an older week doesn't count
    Lost = Sweep(db, C, {1: Member(1), 2: Member(2)})
    assert Lost == [] and Balance(db, 1) == 17_000 and Balance(db, 2) == 17_000 - 1500
    Docs = {D["plot"]: D for D in db.db[R.PLOTS].find()}
    assert all(D["rent_due"] > datetime.now() for D in Docs.values())  # next week


def test_two_unpaid_weeks_lose_the_plot():
    db, C = Service()
    Rich(db, 1, balance=3000)
    Run(C.Buy(Member(1), "xicheng-1", Who(Member(1), Sections()), {}))
    Due(db, "xicheng-1")
    assert Sweep(db, C, {1: Member(1)}) == []
    assert db.db[R.PLOTS].find_one({})["unpaid"] == 1
    Due(db, "xicheng-1")
    Lost = Sweep(db, C, {1: Member(1)})
    assert [D["plot"] for D, Why in Lost] == ["xicheng-1"] and Lost[0][1] == "rent"
    assert db.db[R.PLOTS].count_documents({}) == 0


def test_stopping_the_boost_gives_a_day_of_grace():
    db, C = Service()
    Rich(db, 1)
    Run(C.Buy(Member(1, booster=True), "gulou-1", Who(Member(1, booster=True), Sections()), {}))
    assert Sweep(db, C, {1: Member(1)}) == []
    assert db.db[R.PLOTS].find_one({})["lost_at"] is not None
    assert Sweep(db, C, {1: Member(1, booster=True)}) == []  # came back: grace cleared
    assert db.db[R.PLOTS].find_one({})["lost_at"] is None
    db.db[R.PLOTS].update_one({}, {"$set": {"lost_at": datetime.now(timezone.utc) - timedelta(days=3)}})
    Lost = Sweep(db, C, {1: Member(1)})
    assert Lost[0][1] == "role" and db.db[R.PLOTS].count_documents({}) == 0


def test_discord_trouble_never_frees_a_plot():
    db, C = Service()
    Rich(db, 1)
    Run(C.Buy(Member(1, booster=True), "gulou-1", Who(Member(1, booster=True), Sections()), {}))
    db.db[R.PLOTS].update_one({}, {"$set": {"lost_at": datetime.now(timezone.utc) - timedelta(days=3)}})

    async def member(uid):
        return False

    async def last(uid):
        return None

    assert Run(C.Sweep(G, {}, member, lambda M: {}, last)) == []
    assert db.db[R.PLOTS].count_documents({}) == 1


def test_picture_is_a_png():
    for Night in (False, True):
        Png = Render.Draw({"xicheng-1", "gulou-2", "hutongs-5", "sanlitun-1"}, night=Night)
        assert Png[:8] == b"\x89PNG\r\n\x1a\n" and len(Png) > 50_000


def test_night_follows_the_server_clock():
    Noon = datetime(2026, 1, 1, 17, tzinfo=timezone.utc)  # 12:00 at UTC-5
    assert not Render.IsNight(-5, Noon)
    assert Render.IsNight(-5, Noon + timedelta(hours=8))  # 20:00
    assert Render.IsNight(-5, Noon - timedelta(hours=7))  # 5:00
    assert not Render.IsNight(-5, Noon - timedelta(hours=5))  # 7:00


def test_every_plot_has_a_sprite_in_the_atlas():
    from core.city import sprites as S

    Names = S.Atlas()["sprites"]
    for Plot in P.Plots():
        for Owned in (False, True):
            assert S.SpriteFor(Plot, Owned) in Names
            assert S.SpriteFor(Plot, Owned) == S.SpriteFor(dict(Plot), Owned)  # same answer every time
    assert all(L["sprite"] in Names for L in S.Landmarks())


# ---------------- website ----------------
class Guild:
    id = G

    def __init__(self, members):
        self.members = {M.id: M for M in members}

    def get_member(self, id):
        return self.members.get(id)


def Web(user_id=1, booster=False, share=None):
    """A logged-in website client. share: another client, to be someone else in the same server."""
    db = share.db_ if share else DB()
    members = [Member(1, [NOVATO], booster=booster), Member(2), Member(3)]
    guild = share.guild_ if share else Guild(members)
    for M in members:
        M.guild = guild

    async def member(uid):
        return guild.get_member(uid)

    async def cfg():
        return {}

    async def lv():
        return L.SETTINGS

    async def sections(gid):
        return Sections()

    async def eco():
        return {"currency": {"name": "Créditos", "emoji": "🪙"}}

    from core.city.home import Homes

    Eco_ = EconomyService(db)
    from core.city.visits import Visits
    from core.city.wardrobe import Wardrobe

    async def FakeTitles(ids):
        return {I: f"Canción {I}" for I in ids}

    city = share.city if share else WebCity(City(db, Eco_), lambda: guild, sections, eco, homes=Homes(db, Eco_), wardrobe=Wardrobe(db, Eco_),
                   visits=Visits(db), titles=FakeTitles)
    backend = Backend(lambda: guild, member, cfg, lv, city=city)
    app = CreateApp(WebSettings(SECRET, "cid", "csecret", "https://loji.test", G), db, backend, OAuth(user_id))
    app.state.backend = backend
    client = TestClient(app, base_url="https://loji.test", headers={SECRET_HEADER: SECRET})
    Login(client)
    client.city, client.db_, client.guild_ = city, db, guild
    return client, db


def test_website_map_buy_and_leave():
    client, db = Web(booster=True)
    Rich(db, 1)
    D = client.get("/api/city").json()
    assert len(D["plots"]) == 316 and D["me"]["balance"] == 20_000 and D["me"]["plots"] == []
    assert D["barrios"]["hutongs"]["locked"].startswith("Los Hutongs") and D["barrios"]["gulou"]["locked"] is None
    assert D["barrios"]["xicheng"] == {"price": 3000, "rent": 1500, "locked": None}
    R_ = client.post("/api/city/buy", json={"plot": "fengtai-4"})
    assert R_.status_code == 200, R_.text
    assert R_.json() == {"plot": "fengtai-4", "name": "Fengtai #4", "price": 3000, "balance": 17_000}
    D = client.get("/api/city").json()
    Mine = next(X for X in D["plots"] if X["id"] == "fengtai-4")
    assert Mine["mine"] and Mine["owner"]["name"] == "user1" and not D["me"]["has_home"]  # a booster: room for a 2nd house
    assert client.post("/api/city/buy", json={"plot": "hutongs-1"}).status_code == 403
    assert client.post("/api/city/buy", json={"plot": "gulou-1"}).status_code == 200  # the booster extra
    assert client.post("/api/city/leave", json={"plot": "fengtai-4"}).json()["refund"] == 2619
    assert client.get("/api/me").json()["house"] is None


def test_profile_shows_the_house():
    client, db = Web()
    Rich(db, 1)
    client.post("/api/city/buy", json={"plot": "guomao-2"})
    H = client.get("/api/members/1").json()["house"]
    assert H == {"id": "guomao-2", "name": "Guomao #2", "barrio": "guomao", "barrio_name": "Guomao"}


def test_someone_else_cannot_leave_my_plot():
    client, db = Web(user_id=2)
    Rich(db, 2)
    db.db[R.PLOTS].insert_one({"_id": f"{G}:xicheng-1", "guild_id": G, "user_id": 1, "plot": "xicheng-1", "barrio": "xicheng", "price": 3000})
    assert client.post("/api/city/leave", json={"plot": "xicheng-1"}).status_code == 404
    assert client.post("/api/city/buy", json={"plot": "xicheng-1"}).status_code == 409
    assert client.post("/api/city/sell", json={"plot": "xicheng-1"}).status_code == 404
