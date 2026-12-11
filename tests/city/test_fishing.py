"""Fishing: the server picks the fish and the timing, checks the fight, and pays up to a daily limit by rod level."""

import random
from collections import Counter

import pytest

from core.city import fishing as F
from core.city.rules import CityError
from core.economy.service import EconomyService
from tests.city.test_city import G, Balance, Rich, Run, Web


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def Setup(balance=0, seed=1):
    _, db = Web()
    if balance:
        Rich(db, 1, balance)
    clock = Clock()
    fishing = F.Fishing(db, EconomyService(db), rng=random.Random(seed), clock=clock)
    return fishing, db, clock


def Catch(fishing, clock, uid=1, power=0.5, night=False, fight=10.0):
    C = Run(fishing.Cast(G, uid, power, night))
    clock.t += C["bite_in"] + 0.2
    H = Run(fishing.Hook(G, uid, C["cast"]))
    assert H["hooked"], H
    clock.t += fight
    return Run(fishing.Land(G, uid, C["cast"], True))


def test_the_catalog_is_sound():
    assert len(F.ORDER) == 20
    for Id in F.ORDER:
        D = F.Fish(Id)
        assert D["rarity"] in F.RARITY and D["difficulty"] in F.FIGHT_MIN and D["size"][0] < D["size"][1]
    for R in F.RARITY:  # by day and by night there's always something of every rarity
        assert any(F.FISH[I][1] == R and F.FISH[I][4] != "noche" for I in F.ORDER)
        assert any(F.FISH[I][1] == R and F.FISH[I][4] != "dia" for I in F.ORDER)
    assert [F.RODS[L]["price"] for L in (2, 3)] == [1500, 2000]
    assert [F.RODS[L]["cap"] for L in (1, 2, 3)] == [1500, 2000, 2500]


def test_deeper_casts_bring_rarer_fish_and_night_fish_only_at_night():
    R = random.Random(3)
    Shallow = Counter(F.FISH[F.Pick(0.0, False, R)][1] for _ in range(4000))
    Deep = Counter(F.FISH[F.Pick(1.0, False, R)][1] for _ in range(4000))
    assert Deep["legendario"] > Shallow["legendario"] and Deep["comun"] < Shallow["comun"]
    assert all(F.FISH[F.Pick(0.7, False, R)][4] != "noche" for _ in range(2000))
    assert all(F.FISH[F.Pick(0.7, True, R)][4] != "dia" for _ in range(2000))


def test_a_full_catch_goes_to_the_basket():
    fishing, db, clock = Setup()
    Out = Catch(fishing, clock)
    assert Out["landed"] and Out["basket"] == 1
    Lo, Hi = Out["fish"]["size"]
    assert Lo <= Out["size"] <= Hi
    S = Run(fishing.State(G, 1))
    assert S["basket"][0]["fish"] == Out["fish"]["id"] and S["caught"] == 1 and S["rod"]["level"] == 1


def test_hook_too_early_or_too_late_loses_it():
    fishing, _, clock = Setup()
    C = Run(fishing.Cast(G, 1, 0.5, False))
    clock.t += C["bite_in"] - 1.0
    assert Run(fishing.Hook(G, 1, C["cast"]))["hooked"] is False
    C = Run(fishing.Cast(G, 1, 0.5, False))
    clock.t += C["bite_in"] + C["window"] + F.HOOK_LATE + 0.1
    assert Run(fishing.Hook(G, 1, C["cast"]))["hooked"] is False
    with pytest.raises(CityError):  # that cast is gone
        Run(fishing.Hook(G, 1, C["cast"]))


def test_hooking_tells_how_it_fights_not_which_fish():
    fishing, _, clock = Setup()
    C = Run(fishing.Cast(G, 1, 0.5, False))
    assert "fish" not in C
    clock.t += C["bite_in"]
    H = Run(fishing.Hook(G, 1, C["cast"]))
    assert set(H) == {"hooked", "difficulty", "moves", "rarity", "seed"}


def test_a_fight_too_short_to_be_real_loses_the_fish():
    fishing, _, clock = Setup()
    Out = Catch(fishing, clock, fight=0.5)
    assert Out["landed"] is False
    assert Run(fishing.State(G, 1))["basket"] == []


def test_giving_up_the_fight():
    fishing, _, clock = Setup()
    C = Run(fishing.Cast(G, 1, 0.5, False))
    clock.t += C["bite_in"]
    Run(fishing.Hook(G, 1, C["cast"]))
    clock.t += 10
    assert Run(fishing.Land(G, 1, C["cast"], False))["landed"] is False


def test_someone_elses_cast_is_not_yours():
    fishing, _, clock = Setup()
    C = Run(fishing.Cast(G, 1, 0.5, False))
    clock.t += C["bite_in"]
    with pytest.raises(CityError):
        Run(fishing.Hook(G, 2, C["cast"]))


def test_selling_pays_up_to_the_daily_limit_and_keeps_the_rest():
    fishing, db, _ = Setup()
    Basket = [{"fish": "pez-dragon", "size": 100, "price": 800, "ts": 0}] * 3
    db.db[F.COLLECTION].insert_one({"_id": f"{G}:1", "basket": Basket})
    Out = Run(fishing.Sell(G, 1))
    assert Out["coins"] == 800 and Out["sold"] == 1 and Out["kept"] == 2  # 1600 > 1500
    assert Balance(db, 1) == 800
    with pytest.raises(CityError):  # 700 left today: the next one (800) doesn't fit
        Run(fishing.Sell(G, 1))
    assert len(Run(fishing.State(G, 1))["basket"]) == 2


def test_a_new_day_resets_the_limit():
    fishing, db, _ = Setup()
    db.db[F.COLLECTION].insert_one({"_id": f"{G}:1", "basket": [{"fish": "sardina", "size": 10, "price": 30, "ts": 0}],
                                    "day": "2000-01-01", "sold": 1500})
    assert Run(fishing.State(G, 1))["sold_today"] == 0
    assert Run(fishing.Sell(G, 1))["coins"] == 30


def test_rod_upgrades_cost_coins_and_raise_the_limit():
    fishing, db, _ = Setup(balance=4000)
    S = Run(fishing.Upgrade(G, 1))
    assert S["rod"]["level"] == 2 and S["cap"] == 2000 and Balance(db, 1) == 2500
    S = Run(fishing.Upgrade(G, 1))
    assert S["rod"]["level"] == 3 and S["cap"] == 2500 and Balance(db, 1) == 500 and S["next"] is None
    with pytest.raises(CityError, match="máximo"):
        Run(fishing.Upgrade(G, 1))


def test_no_money_no_rod():
    fishing, db, _ = Setup(balance=999)
    with pytest.raises(CityError, match="No te alcanza"):
        Run(fishing.Upgrade(G, 1))
    assert Balance(db, 1) == 999 and Run(fishing.State(G, 1))["rod"]["level"] == 1


def test_a_full_basket_stops_casting():
    fishing, db, _ = Setup()
    db.db[F.COLLECTION].insert_one({"_id": f"{G}:1", "basket": [{"fish": "sardina", "size": 10, "price": 30, "ts": 0}] * F.BASKET_MAX})
    with pytest.raises(CityError, match="llena"):
        Run(fishing.Cast(G, 1, 0.5, False))


def test_the_website_routes():
    client, db = Web()
    client.app.state.backend.fishing = F.Fishing(db, EconomyService(db), rng=random.Random(2))
    S = client.get("/api/plaza/fish").json()
    assert S["rod"]["level"] == 1 and len(S["fish"]) == 20 and S["cap"] == 1500
    C = client.post("/api/plaza/fish/cast", json={"power": 0.4, "night": True}).json()
    assert C["bite_in"] > 0 and "fish" not in C
    assert client.post("/api/plaza/fish/sell", json={}).status_code == 400  # empty basket
    assert client.post("/api/plaza/fish/upgrade", json={}).status_code == 400  # no coins
    assert client.post("/api/plaza/fish/nada", json={}).status_code == 404


def test_the_fish_pictures_are_up_to_date():
    # python -m core.city.fish_art draws web/public/plaza/fish.png: one 32x16 cell per fish, in ORDER
    from PIL import Image, ImageChops

    from core.city import fish_art as A

    Sheet = Image.open(A.OUT).convert("RGBA")
    assert Sheet.size == (A.CW * len(F.ORDER), A.CH)
    for i, Id in enumerate(F.ORDER):
        assert ImageChops.difference(Sheet.crop((i * A.CW, 0, (i + 1) * A.CW, A.CH)), A.Draw(Id)).getbbox() is None, Id
