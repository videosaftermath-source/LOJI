"""Companions (core/city/companions.py): buying for 4000, taking one out, booster and VIP pets, the website."""
import json
import os

from PIL import Image

from core.city import companions as C
from core.city.companions import Companions
from core.economy.constants import LEDGER
from core.economy.service import EconomyService
from tests.city.test_city import LEYENDA, Balance, Member, Rich, Run, Sections, Web
from tests.economy.fakes import DB

G = 1
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))


def Pets():
    db = DB()
    return db, Companions(db, EconomyService(db))


# ---------------- catalog and art ----------------
def test_catalog_23_pets_in_three_groups():
    assert len(C.CATALOG) == 23 and len(C.BY_ID) == 23
    Count = {G_: sum(1 for _, _, g in C.CATALOG if g == G_) for G_ in C.GROUPS}
    assert Count["booster"] == 5 and sum(Count.values()) == 23 and C.PRICE == 4000


def test_every_pet_has_both_sprites():
    Atlas = json.load(open(os.path.join(ROOT, "web/public/pets/atlas.json")))
    Sheet = Image.open(os.path.join(ROOT, "web/public/pets/sheet.png"))
    for Id in C.BY_ID:
        P = Atlas["pets"][Id]
        for Size in ("big", "mini"):
            for Anim in ("idle", "walk"):
                assert P[Size][Anim], (Id, Size, Anim)
                for X, Y, W, H in P[Size][Anim]:
                    assert X + W <= Sheet.width and Y + H <= Sheet.height
        assert P["mini"]["idle"][0][3] < P["big"]["idle"][0][3]  # the mini really is smaller
    assert len(Atlas["pets"]["perrito"]["big"]["walk"]) == 4  # the dog has real frames


def test_who_may_have_which():
    assert C.Allowed("todos", False, None)
    assert not C.Allowed("booster", False, None) and C.Allowed("booster", True, None)
    assert not C.Allowed("vip", True, None) and C.Allowed("vip", False, "icono")


# ---------------- service ----------------
def test_buy_charges_4000_and_the_first_comes_out():
    db, P = Pets()
    Rich(db, 1, 10_000)
    Out = Run(P.Buy(G, 1, "koala", False, None))
    assert Out["pet"] == "koala" and Out["balance"] == 6000 and Balance(db, 1) == 6000
    assert Run(P.Get(G, 1))["active"] == "koala"
    assert db.db[LEDGER].find_one({"ref": "pet:koala"})
    Run(P.Buy(G, 1, "shiba", False, None))
    D = Run(P.Get(G, 1))
    assert D["owned"] == ["koala", "shiba"] and D["active"] == "koala"  # the second waits at home
    assert Balance(db, 1) == 2000


def test_cannot_buy_twice_nor_without_money():
    db, P = Pets()
    Rich(db, 1, 4500)
    Run(P.Buy(G, 1, "koala", False, None))
    for Pet, Code in (("koala", 400), ("shiba", 402), ("dragon", 404)):
        try:
            Run(P.Buy(G, 1, Pet, False, None))
            raise AssertionError(Pet)
        except C.R.CityError as e:
            assert e.status == Code, (Pet, e.status)
    assert Balance(db, 1) == 500 and Run(P.Get(G, 1))["owned"] == ["koala"]


def test_booster_and_vip_pets_need_the_status():
    db, P = Pets()
    Rich(db, 1, 20_000)
    Booster = next(I for I, _, g in C.CATALOG if g == "booster")
    Vip = next(I for I, _, g in C.CATALOG if g == "vip")
    for Pet, b, v in ((Booster, False, None), (Vip, True, None)):
        try:
            Run(P.Buy(G, 1, Pet, b, v))
            raise AssertionError(Pet)
        except C.R.CityError as e:
            assert e.status == 403 and e.args[0] == C.NEEDS[C.BY_ID[Pet]["group"]]
    assert Balance(db, 1) == 20_000
    Run(P.Buy(G, 1, Booster, True, None))
    Run(P.Buy(G, 1, Vip, False, "icono"))
    # the boost ends: still theirs, but it stays home until it's back
    Run(P.Use(G, 1, Booster, True, None))
    assert Run(P.Out(G, 1, True, None)) == Booster and Run(P.Out(G, 1, False, None)) is None
    assert Run(P.Outs(G, {1: (False, None)})) == {} and Run(P.Outs(G, {1: (True, None), 2: (False, None)})) == {1: Booster}
    try:
        Run(P.Use(G, 1, Booster, False, None))
        raise AssertionError
    except C.R.CityError as e:
        assert e.status == 403
    assert Booster in Run(P.Get(G, 1))["owned"]


def test_use_only_your_own_and_none():
    db, P = Pets()
    Rich(db, 1, 5000)
    Run(P.Buy(G, 1, "koala", False, None))
    try:
        Run(P.Use(G, 1, "shiba", False, None))
        raise AssertionError
    except C.R.CityError as e:
        assert e.status == 404
    assert Run(P.Use(G, 1, None, False, None)) is None and Run(P.Out(G, 1, False, None)) is None
    assert Run(P.Use(G, 1, "koala", False, None)) == "koala"


# ---------------- website ----------------
def Site(**kw):
    client, db = Web(**kw)
    client.city.companions = Companions(db, EconomyService(db))
    return client, db


def test_website_shop_buy_and_use():
    client, db = Site()
    Rich(db, 1, 8000)
    D = client.get("/api/city/pets").json()
    assert D["price"] == 4000 and D["balance"] == 8000 and D["active"] is None and D["booster"] is False and not D["vip"]
    assert len(D["list"]) == 23 and D["groups"] == C.GROUPS
    Locked = {P["id"] for P in D["list"] if not P["allowed"]}
    assert Locked == {I for I, _, g in C.CATALOG if g != "todos"}
    R_ = client.post("/api/city/pets/buy", json={"pet": "shiba"})
    assert R_.status_code == 200, R_.text
    D = R_.json()
    assert D["balance"] == 4000 and D["active"] == "shiba" and next(P for P in D["list"] if P["id"] == "shiba")["owned"]
    assert client.post("/api/city/pets/buy", json={"pet": next(iter(Locked))}).status_code == 403
    assert client.post("/api/city/pets/use", json={"pet": None}).json()["active"] is None
    assert client.post("/api/city/pets/use", json={"pet": "shiba"}).json()["active"] == "shiba"
    assert client.post("/api/city/pets/nap", json={}).status_code == 404
    assert client.get("/api/plaza/me").json()["pet"] == "shiba"


def test_website_vip_sees_the_vip_pets():
    client, db = Site()
    client.guild_.members[1].roles.append(type(client.guild_.members[1].roles[0])(id=LEYENDA))
    D = client.get("/api/city/pets").json()
    assert D["vip"] and D["booster"] is True and all(P["allowed"] for P in D["list"])


def test_website_house_shows_the_pets_of_who_is_in():
    client, db = Site()
    Rich(db, 1)
    assert client.post("/api/city/buy", json={"plot": "fengtai-4"}).status_code == 200
    assert client.get("/api/city/home/fengtai-4").json()["pets"] == {}
    assert client.post("/api/city/pets/buy", json={"pet": "koala"}).status_code == 200
    assert client.get("/api/city/home/fengtai-4").json()["pets"] == {"1": "koala"}


def test_without_companions_the_rest_still_works():
    client, db = Web()
    assert client.get("/api/city/pets").status_code == 503
    assert client.get("/api/plaza/me").json()["pet"] is None


# ---------------- on the profile ----------------
def test_profile_shows_the_avatar_and_its_pet_and_can_hide_them():
    client, db = Site()
    Rich(db, 1, 8000)
    assert client.get("/api/me").json()["figure"] is None  # no avatar yet
    client.get("/api/city/avatar")  # makes it
    F = client.get("/api/me").json()["figure"]
    assert F["shown"] and F["pet"] is None and F["look"]["body"] in ("a", "b")
    client.post("/api/city/pets/buy", json={"pet": "koala"})
    assert client.get("/api/me").json()["figure"]["pet"] == "koala"
    assert client.post("/api/city/avatar/profile", json={"show": False}).json() == {"shown": False}
    assert client.get("/api/me").json()["figure"]["shown"] is False  # I still see it, to turn it back on
    Other, _ = Web(user_id=2, share=client)
    assert Other.get("/api/members/1").json()["figure"] is None  # the others don't
    client.post("/api/city/avatar/profile", json={"show": True})
    assert Other.get("/api/members/1").json()["figure"]["pet"] == "koala"


def test_the_perfil_card_draws_the_figure():
    import io

    from core import rank_card as RC
    from core.city import figure as FG

    db, P = Pets()
    M = Member(1)
    assert Run(FG.Load(db, M, Sections())) is None
    Look = {"body": "a", "skin": "clara", "eyes": "azul", "hair": "corto", "hair_color": "negro", "top": "camiseta-negra",
            "bottom": "vaqueros", "shoes": "zapatillas-blancas", "outfit": None, "head": None, "face": None}
    db.db["city_avatars"].insert_one({"_id": f"{G}:1", "guild_id": G, "user_id": 1, "look": Look, "owned": []})
    db.db[C.COLLECTION].insert_one({"_id": f"{G}:1", "active": "dino"})  # a booster pet, and they aren't one
    Alone = Run(FG.Load(db, M, Sections()))
    db.db[C.COLLECTION].update_one({"_id": f"{G}:1"}, {"$set": {"active": "koala"}})
    With = Run(FG.Load(db, M, Sections()))
    assert With.width > Alone.width and With.height == Alone.height
    db.db["city_avatars"].update_one({"_id": f"{G}:1"}, {"$set": {"profile": False}})
    assert Run(FG.Load(db, M, Sections())) is None
    Card = RC.DrawProfile(RC.BannerImage(RC.DEFAULT_BANNER), None, "Alguien con un nombre larguísimo de verdad", None, None, None,
                          None, 0, None, None, 0, 0, [("Staff", (230, 126, 34))] * 8, "Sótano", [], With)
    assert Image.open(io.BytesIO(Card)).size == (RC.PW, RC.PH)
