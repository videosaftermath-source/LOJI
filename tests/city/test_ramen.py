"""El puesto de ramen: the server checks the shift's log, pays 5 a bowl plus tips for a streak, up to 1500 a day."""

import random

import pytest

from core.city import ramen as RA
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
    return RA.Ramen(db, EconomyService(db), rng=random.Random(1), clock=clock), db, clock


def Shift(ramen, clock, log, uid=1, took=None):
    S = Run(ramen.Start(G, uid))
    clock.t += took if took is not None else len(log) * 4
    return Run(ramen.Finish(G, uid, S["shift"], log))


def test_coins_and_tips():
    assert RA.Coins("OOOOO") == 25  # no tip for the first five
    assert RA.Coins("O" * 6) == 25 + 7  # the 6th in a row: +2
    assert RA.Coins("OOOOOXO") == 30  # a mistake resets the streak
    assert RA.Coins("O" * 40) == 25 + 35 + 45 + 55 + 65 + 15 * 15  # the tip stops growing at +10


def test_what_a_valid_shift_looks_like():
    assert RA.Valid("O" * 40) and RA.Valid("XXXXX") and RA.Valid("OXOXO") and RA.Valid("")
    assert not RA.Valid("O" * 41)
    assert not RA.Valid("XXXXXO")  # nothing after the fifth mistake
    assert not RA.Valid("OOA") and not RA.Valid(None)


def test_a_shift_pays():
    ramen, db, clock = Setup()
    Out = Shift(ramen, clock, "O" * 12 + "X")
    assert Out["coins"] == RA.Coins("O" * 12) == Balance(db, 1)
    assert Out["new_best"] and Out["bowls"] == 12 and Out["mistakes"] == 1


def test_the_daily_limit():
    ramen, db, clock = Setup()
    for _ in range(4):
        Shift(ramen, clock, "O" * 40)
    assert Balance(db, 1) == RA.CAP
    assert Shift(ramen, clock, "O" * 40)["coins"] == 0


def test_too_fast_or_impossible_is_refused():
    ramen, db, clock = Setup()
    with pytest.raises(CityError, match="no cuadra"):
        Shift(ramen, clock, "O" * 40, took=20)
    with pytest.raises(CityError, match="no cuadra"):
        Shift(ramen, clock, "O" * 41)
    assert Run(ramen.State(G, 1))["best"] == 0


def test_a_shift_finishes_once():
    ramen, db, clock = Setup()
    S = Run(ramen.Start(G, 1))
    clock.t += 30
    with pytest.raises(CityError):
        Run(ramen.Finish(G, 2, S["shift"], "O"))
    Run(ramen.Finish(G, 1, S["shift"], "O"))
    with pytest.raises(CityError, match="terminó"):
        Run(ramen.Finish(G, 1, S["shift"], "O"))


def test_the_website_routes():
    client, db = Web()
    client.app.state.backend.ramen = RA.Ramen(db, EconomyService(db), rng=random.Random(2))
    S = client.get("/api/plaza/ramen").json()
    assert S["cap"] == RA.CAP and S["shift"] == 40
    R = client.post("/api/plaza/ramen/start", json={}).json()
    assert R["shift"] and isinstance(R["seed"], int)
    assert client.post("/api/plaza/ramen/finish", json={"shift": R["shift"], "log": ""}).json()["coins"] == 0
    assert client.post("/api/plaza/ramen/nada", json={}).status_code == 404


def test_the_pictures_are_up_to_date(tmp_path):
    # python -m core.city.ramen_art draws them
    from PIL import Image, ImageChops

    from core.city import ramen_art

    ramen_art.Write(str(tmp_path))
    for name in ("ramen_bg.png", "ramen_sprites.png"):
        A = Image.open(tmp_path / name).convert("RGBA")
        B = Image.open(f"{ramen_art.OUT_DIR}/{name}").convert("RGBA")
        assert A.size == B.size and ImageChops.difference(A, B).getbbox() is None, name
