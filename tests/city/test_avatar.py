"""Avatars: the art, the free changes and the clothes people buy."""

import json
import os
import random

from core.city import avatar as AV
from core.city.wardrobe import Wardrobe
from core.economy.service import EconomyService
from tests.city.test_city import G, Balance, Rich, Run, Web
from tests.economy.fakes import DB


def test_every_layer_is_drawn_and_in_the_atlas():
    Atlas = json.load(open(os.path.join(AV.OUT_DIR, "atlas.json")))
    assert set(Atlas["sprites"]) == set(AV.Names()) and Atlas["size"] == list(AV.SIZE)
    Look = AV.Starter(random.Random(3))
    I = AV.Draw(Look)
    assert I.size == AV.SIZE and I.getbbox()
    assert all(N in Atlas["sprites"] for N in AV.Layers(Look))
    assert AV.Layers({**Look, "outfit": "smoking-noir"})[2] == "item:smoking-noir:" + Look["body"]  # an outfit replaces the rest


def test_prices_follow_the_lines():
    for Id, (Name, Slot, Price, Line, *_) in AV.ITEMS.items():
        if Line in ("inicial", "exclusivo"):
            assert Price == 0
        elif Slot == "shoes":
            assert Price == 600, Id
        elif Line == "lujo":
            assert Slot == "outfit" and Price == 11_500
        else:
            assert 1150 <= Price <= 5750, Id


def Setup(balance=50_000):
    db = DB()
    Eco = EconomyService(db)
    W = Wardrobe(db, Eco)
    if balance:
        Rich(db, 1, balance)
    return db, W


def test_someone_new_gets_a_free_random_look_with_its_clothes():
    db, W = Setup(0)
    D = Run(W.Get(G, 1))
    L = D["look"]
    assert {L["top"], L["bottom"], L["shoes"]} == set(D["owned"]) and L["outfit"] is None
    assert Run(W.Get(G, 1))["look"] == L  # made once


def test_free_changes_and_buying_clothes():
    db, W = Setup()
    Run(W.Get(G, 1))
    Run(W.SetLook(G, 1, {"skin": "oscura", "hair": "afro", "hair_color": "rosa", "eyes": "verde", "body": "b"}, False))
    assert Balance(db, 1) == 50_000  # all free
    try:
        Run(W.SetLook(G, 1, {"top": "chaqueta-tang"}, False))
        assert False
    except Exception as e:
        assert e.status == 403
    Run(W.Buy(G, 1, "chaqueta-tang", False))
    Run(W.Buy(G, 1, "smoking-noir", False))
    assert Balance(db, 1) == 50_000 - 5750 - 11_500
    L = Run(W.SetLook(G, 1, {"outfit": "smoking-noir"}, False))["look"]
    assert L["outfit"] == "smoking-noir"
    L = Run(W.SetLook(G, 1, {"top": "chaqueta-tang"}, False))["look"]
    assert L["top"] == "chaqueta-tang" and L["outfit"] is None  # dressing piece by piece takes the outfit off
    try:
        Run(W.Buy(G, 1, "chaqueta-tang", False))
        assert False
    except Exception as e:
        assert e.status == 409


def test_vibe_is_for_boosters_and_comes_off_when_the_boost_ends():
    db, W = Setup()
    Run(W.Get(G, 1))
    try:
        Run(W.Buy(G, 1, "chaqueta-vibe", False))
        assert False
    except Exception as e:
        assert e.status == 403
    Run(W.Buy(G, 1, "chaqueta-vibe", True))
    Run(W.SetLook(G, 1, {"top": "chaqueta-vibe"}, True))
    assert Run(W.Get(G, 1, True))["look"]["top"] == "chaqueta-vibe"
    assert Run(W.Get(G, 1, False))["look"]["top"].startswith("camiseta-basica")


def test_website_avatar_and_the_owner_in_the_house():
    client, db = Web()
    Rich(db, 1)
    D = client.get("/api/city/avatar").json()
    assert D["look"]["body"] in ("a", "b") and D["options"]["hair"]["afro"] == "Afro" and not D["booster"]
    assert any(C["id"] == "vestido-barroco" and C["price"] == 11_500 for C in D["catalog"])
    assert client.post("/api/city/avatar/buy", json={"item": "zapatillas-blancas"}).json()["balance"] == 20_000 - 600
    R_ = client.post("/api/city/avatar/look", json={"shoes": "zapatillas-blancas", "hair_color": "azul"})
    assert R_.status_code == 200 and R_.json()["look"]["shoes"] == "zapatillas-blancas"
    assert client.post("/api/city/avatar/look", json={"skin": "verde"}).status_code == 400
    client.post("/api/city/buy", json={"plot": "guomao-1"})
    H = client.get("/api/city/home/guomao-1").json()
    assert H["looks"]["1"]["hair_color"] == "azul"


def test_hats_and_glasses_go_over_an_outfit_and_come_off():
    db, W = Setup()
    Run(W.Get(G, 1))
    Run(W.Buy(G, 1, "smoking-noir", False))
    Run(W.Buy(G, 1, "nieve-head", False))
    Run(W.SetLook(G, 1, {"outfit": "smoking-noir"}, False))
    L = Run(W.SetLook(G, 1, {"head": "nieve-head"}, False))["look"]
    assert L["head"] == "nieve-head" and L["outfit"] == "smoking-noir"
    assert "hair:" in AV.Layers(L)[-2] and AV.Layers(L)[-2].endswith(":gorro")  # the hair is cut under the hat
    try:
        Run(W.SetLook(G, 1, {"face": "nieve-head"}, False))
        assert False
    except Exception as e:
        assert e.status == 400
    assert Run(W.SetLook(G, 1, {"head": None}, False))["look"]["head"] is None


def test_clothes_sell_back_at_90_minus_tax():
    from core.city import rules as R_

    db = DB()
    Eco = EconomyService(db)
    Rich(db, 1, 50_000)
    W = Wardrobe(db, Eco)
    Doc = Run(W.Get(G, 1))
    Run(W.Buy(G, 1, "chaqueta-tang", False))
    Run(W.SetLook(G, 1, {"top": "chaqueta-tang"}, False))
    try:
        Run(W.Sell(G, 1, "chaqueta-tang"))  # wearing it
        assert False
    except R_.CityError as e:
        assert e.status == 409
    Run(W.SetLook(G, 1, {"top": Doc["look"]["top"]}, False))
    Price = AV.ITEMS["chaqueta-tang"][2]
    Out = Run(W.Sell(G, 1, "chaqueta-tang"))
    assert Out["paid"] == R_.SellBack(Price)[0] and Out["balance"] == 50_000 - Price + Out["paid"]
    assert "chaqueta-tang" not in Run(W.Get(G, 1))["owned"]
    for Item in ("chaqueta-tang", Doc["look"]["shoes"]):  # not yours anymore / a free basic
        try:
            Run(W.Sell(G, 1, Item))
            assert False
        except R_.CityError as e:
            assert e.status in (400, 404)


def test_exclusive_body_hair_and_clothes_are_only_for_their_member():
    from core.city import rules as R_
    from core.city import wardrobe as WD

    Me = 916770626356781087
    db, W = Setup(0)
    Rich(db, Me, 50_000)
    Mine = set(AV.EXCLUSIVE[Me]["items"])
    # theirs from the start, free, in their editor and their shop
    assert Mine <= set(Run(W.Get(G, Me))["owned"]) and Balance(db, Me) == 50_000
    L = Run(W.SetLook(G, Me, {"body": "c", "hair": "wolf", "hair_color": "cobrizo", "top": "camisa-leopardo",
                              "bottom": "chandal-grafiti", "shoes": "botas-plataforma", "face": "pendientes-plata"}, False))["look"]
    assert L["body"] == "c" and L["top"] == "camisa-leopardo"
    assert AV.Draw(L).getbbox()
    O = WD.Options(Me)
    assert "c" in O["bodies"] and "wolf" in O["hair"] and "cobrizo" in O["hair_colors"] and "exclusivo" in O["lines"]
    assert Mine <= {C["id"] for C in WD.Catalog(Me)}
    # not for sale, and they can't be sold back
    for Do in (lambda: W.Buy(G, 1, "camisa-leopardo", False), lambda: W.Sell(G, Me, "chandal-grafiti")):
        try:
            Run(Do())
            assert False
        except R_.CityError as e:
            assert e.status in (400, 404)
    # nobody else sees them or can put them on
    Run(W.Get(G, 1))
    O = WD.Options(1)
    assert "c" not in O["bodies"] and "wolf" not in O["hair"] and "cobrizo" not in O["hair_colors"] and "exclusivo" not in O["lines"]
    assert not Mine & {C["id"] for C in WD.Catalog(1)}
    for Body in ({"body": "c"}, {"hair": "wolf"}, {"hair_color": "cobrizo"}):
        try:
            Run(W.SetLook(G, 1, Body, False))
            assert False
        except R_.CityError as e:
            assert e.status == 400
    try:
        Run(W.SetLook(G, 1, {"top": "camisa-leopardo"}, False))
        assert False
    except R_.CityError as e:
        assert e.status == 403
    # and someone new never gets body C
    assert all(AV.Starter(random.Random(i))["body"] in AV.PUBLIC_BODIES for i in range(40))


def test_the_second_exclusive_outfit_goes_on_and_only_on_them():
    from core.city import rules as R_
    from core.city import mini as M

    Me = 916770626356781087
    db, W = Setup(0)
    Look = {"top": "top-chaleco", "bottom": "cargo-cuadros", "shoes": "botines-lila", "face": "gafas-lila", "head": "gorra-ladeada"}
    assert set(Look.values()) <= set(Run(W.Get(G, Me))["owned"])
    L = Run(W.SetLook(G, Me, {"body": "c", "hair": "wolf", "hair_color": "cobrizo", **Look}, False))["look"]
    assert all(L[k] == v for k, v in Look.items())
    assert "hair:wolf:cobrizo:gorro" in AV.Layers(L)  # the cap hides the hair on top
    assert AV.Draw(L).getbbox() and M.Sheet(L).getbbox()
    Run(W.Get(G, 1))
    for Item in Look.values():
        try:
            Run(W.SetLook(G, 1, {AV.ITEMS[Item][1]: Item}, False))
            assert False
        except R_.CityError as e:
            assert e.status == 403


def test_the_braids_and_the_streaked_black_are_only_theirs():
    from core.city import rules as R_
    from core.city import wardrobe as WD

    Me = 916770626356781087
    db, W = Setup(0)
    L = Run(W.SetLook(G, Me, {"body": "c", "hair": "trenzas", "hair_color": "negro-mechas"}, False))["look"]
    assert L["hair"] == "trenzas" and L["hair_color"] == "negro-mechas"
    H = AV.hair_layer("trenzas", "negro-mechas")
    assert AV.STREAKS["negro-mechas"] in H.values() and AV.TIES["trenzas"][0] in H.values()
    assert not {p for p in H if p[1] >= 24} & set(AV.Base("c"))  # the braids fall behind the body
    O = WD.Options(1)
    assert "trenzas" not in O["hair"] and "negro-mechas" not in O["hair_colors"]
    Run(W.Get(G, 1))
    for Body in ({"hair": "trenzas"}, {"hair_color": "negro-mechas"}):
        try:
            Run(W.SetLook(G, 1, Body, False))
            assert False
        except R_.CityError as e:
            assert e.status == 400
