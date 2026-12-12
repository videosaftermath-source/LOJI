"""Atrapabolsas: the server checks the game's log, pays half a coin a sack and a growing bonus per cart (212 a whole game), up to 1000 a day."""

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


def Cart(n):
    return "B" * SK.GOALS[n] + "C"


CART = Cart(0)
WIN = CART + Cart(1) + "B" * 5 + "+" + "B" * 20 + "C" + Cart(3) + "X" + Cart(4)


def test_the_log_must_be_a_possible_game():
    assert SK.Valid(CART) and SK.Valid("BBBXX") and SK.Valid(WIN) and SK.Valid(CART + Cart(1))
    assert not SK.Valid("BBC")                    # a cart unloaded before its 15 sacks
    assert not SK.Valid(CART + CART)              # the second cart needs 20
    assert not SK.Valid("B" * 16)                 # more sacks than the cart holds
    assert not SK.Valid("XXXB")                   # nothing after the last life
    assert not SK.Valid("+")                      # no peach in the first cart
    assert not SK.Valid(CART + Cart(1) + "++")          # one peach per cart
    assert not SK.Valid(CART + Cart(1) + Cart(2) + Cart(3) + "+")           # and none in the fifth: only the third brings one
    assert not SK.Valid(WIN + "B")                # nothing after the fifth cart
    assert not SK.Valid("BQ") and not SK.Valid(None)


def test_a_game_pays_sacks_carts_and_the_bonus():
    assert SK.Coins("BBBX") == 1                      # half a coin a sack, rounded down
    assert SK.Coins(CART) == 7 + 10                   # the first cart: 15 sacks and its 10
    assert SK.Coins(CART + Cart(1)) == 17 + 10 + 20   # each cart pays more than the one before
    assert SK.Coins(WIN) == 62 + 150 == 212
    # starting over after the first cart pays less, a sack at a time, than playing on
    assert SK.Coins(CART) / 15 < SK.Coins(WIN) / 125
    sacks, db, clock = Setup()
    R = Game(sacks, clock, WIN)
    assert R["won"] and R["carts"] == 5 and R["sacks"] == 125 and R["coins"] == 212 and R["new_best"]
    assert Balance(db, 1) == 212
    S = Run(sacks.State(G, 1))
    assert S["best"] == 212 and S["earned_today"] == 212 and S["carts"] == 5


def test_too_fast_or_unknown_games_are_refused():
    sacks, _, clock = Setup()
    with pytest.raises(CityError):
        Game(sacks, clock, CART, took=3)          # 20 sacks in 3 seconds
    with pytest.raises(CityError) as E:
        Run(sacks.Finish(G, 1, "nope", "B"))
    assert E.value.status == 409


def test_the_daily_limit():
    sacks, db, clock = Setup()
    for _ in range(4):
        Game(sacks, clock, WIN)
    R = Game(sacks, clock, WIN)
    assert R["coins"] == SK.CAP - 4 * 212 and R["earned_today"] == SK.CAP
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
    assert S["cap"] == SK.CAP and S["goals"] == list(SK.GOALS) and S["lives"] == 3
    R = client.post("/api/plaza/sacks/start", json={}).json()
    assert R["game"] and isinstance(R["seed"], int)
    assert client.post("/api/plaza/sacks/finish", json={"game": R["game"], "log": ""}).json()["coins"] == 0
    assert client.post("/api/plaza/sacks/nada", json={}).status_code == 404

