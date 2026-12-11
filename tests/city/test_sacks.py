"""Atrapabolsas: the server checks the game's log, pays 1 a sack and a growing bonus per cart (180 a whole game), up to 1000 a day."""

import random

import pytest

from core.city import sacks as SK
from core.city.rules import CityError
from core.economy.service import EconomyService
from tests.city.test_city import G, Balance, Run, Web


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def Setup():
    _, db = Web()
    clock = Clock()
    return SK.Sacks(db, EconomyService(db), rng=random.Random(1), clock=clock), db, clock


def Game(sacks, clock, log, uid=1, took=None):
    S = Run(sacks.Start(G, uid))
    clock.t += took if took is not None else len(log) * 2
    return Run(sacks.Finish(G, uid, S["game"], log))


CART = "B" * SK.GOAL + "C"
WIN = CART * 2 + "B" * 5 + "+" + "B" * 15 + "C" + CART + "X" + "B" * SK.GOAL + "C"


def test_the_log_must_be_a_possible_game():
    assert SK.Valid(CART) and SK.Valid("BBBXX") and SK.Valid(WIN)
    assert not SK.Valid("BBC")                    # a cart unloaded before its 20 sacks
    assert not SK.Valid("B" * 21)                 # more sacks than the cart holds
    assert not SK.Valid("XXXB")                   # nothing after the last life
    assert not SK.Valid("+")                      # no peach in the first cart
    assert not SK.Valid(CART * 2 + "++")          # one peach per cart
    assert not SK.Valid(CART * 4 + "+")           # and none in the fifth: only the third brings one
    assert not SK.Valid(WIN + "B")                # nothing after the fifth cart
    assert not SK.Valid("BQ") and not SK.Valid(None)


def test_a_game_pays_sacks_carts_and_the_bonus():
    assert SK.Coins("BBBX") == 3
    assert SK.Coins(CART) == 20 + 5                   # the first cart: 20 sacks and its 5
    assert SK.Coins(CART * 2) == 40 + 5 + 10          # each cart pays more than the one before
    assert SK.Coins(WIN) == 180
    # starting over after the first cart pays less, a sack at a time, than playing on
    assert SK.Coins(CART) / 20 < SK.Coins(WIN) / 100
    sacks, db, clock = Setup()
    R = Game(sacks, clock, WIN)
    assert R["won"] and R["carts"] == 5 and R["sacks"] == 100 and R["coins"] == 180 and R["new_best"]
    assert Balance(db, 1) == 180
    S = Run(sacks.State(G, 1))
    assert S["best"] == 180 and S["earned_today"] == 180 and S["carts"] == 5


def test_too_fast_or_unknown_games_are_refused():
    sacks, _, clock = Setup()
    with pytest.raises(CityError):
        Game(sacks, clock, CART, took=3)          # 20 sacks in 3 seconds
    with pytest.raises(CityError) as E:
        Run(sacks.Finish(G, 1, "nope", "B"))
    assert E.value.status == 409


def test_the_daily_limit():
    sacks, db, clock = Setup()
    for _ in range(5):
        Game(sacks, clock, WIN)
    R = Game(sacks, clock, WIN)
    assert R["coins"] == SK.CAP - 5 * 180 and R["earned_today"] == SK.CAP
    assert Game(sacks, clock, CART)["coins"] == 0
    assert Balance(db, 1) == SK.CAP


def test_the_pictures_are_up_to_date(tmp_path):
    # python -m core.city.sacks_art draws them (the yard from core/city/assets/sacos/patio.webp)
    from PIL import Image, ImageChops

    from core.city import sacks_art

    sacks_art.Write(str(tmp_path))
    for name in ("sacos_bg.png", "sacos_sprites.png"):
        A = Image.open(tmp_path / name).convert("RGBA")
        B = Image.open(f"{sacks_art.OUT_DIR}/{name}").convert("RGBA")
        assert A.size == B.size and ImageChops.difference(A, B).getbbox() is None, name


def test_the_website_routes():
    client, db = Web()
    client.app.state.backend.sacks = SK.Sacks(db, EconomyService(db), rng=random.Random(2))
    S = client.get("/api/plaza/sacks").json()
    assert S["cap"] == SK.CAP and S["goal"] == SK.GOAL and S["lives"] == 3
    R = client.post("/api/plaza/sacks/start", json={}).json()
    assert R["game"] and isinstance(R["seed"], int)
    assert client.post("/api/plaza/sacks/finish", json={"game": R["game"], "log": ""}).json()["coins"] == 0
    assert client.post("/api/plaza/sacks/nada", json={}).status_code == 404

