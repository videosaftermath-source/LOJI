"""Las vías del Sótano: the server checks the score fits the run, pays score/10 up to 1500 a day, keeps the ranking."""

import random

import pytest

from core.city import cart as C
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
    return C.Cart(db, EconomyService(db), rng=random.Random(1), clock=clock), db, clock


def Ride(cart, clock, uid=1, score=300, stations=1, took=60, name="Ana"):
    S = Run(cart.Start(G, uid))
    clock.t += took
    return Run(cart.Finish(G, uid, S["run"], score, stations, name=name))


def test_a_run_pays_a_coin_every_ten_points():
    cart, db, clock = Setup()
    Out = Ride(cart, clock, score=345)
    assert Out["coins"] == 34 and Balance(db, 1) == 34
    assert Out["new_best"] and Out["best"] == 345 and Out["week_best"]


def test_the_daily_limit():
    cart, db, clock = Setup()
    for _ in range(6):
        Ride(cart, clock, score=3000, stations=5, took=200)
    assert Balance(db, 1) == C.CAP
    Out = Ride(cart, clock, score=3000, stations=5, took=200)
    assert Out["coins"] == 0 and Out["earned_today"] == C.CAP


def test_a_score_too_big_for_the_time_is_refused():
    cart, db, clock = Setup()
    with pytest.raises(CityError, match="no cuadra"):
        Ride(cart, clock, score=5000, stations=0, took=10)
    with pytest.raises(CityError, match="no cuadra"):  # three stations in 20 seconds
        Ride(cart, clock, score=100, stations=3, took=20)
    assert Run(cart.State(G, 1))["best"] == 0  # nothing paid, nothing kept


def test_a_run_finishes_once_and_only_its_owner_finishes_it():
    cart, db, clock = Setup()
    S = Run(cart.Start(G, 1))
    clock.t += 30
    with pytest.raises(CityError):
        Run(cart.Finish(G, 2, S["run"], 10, 0))
    Run(cart.Finish(G, 1, S["run"], 10, 0))
    with pytest.raises(CityError, match="terminó"):
        Run(cart.Finish(G, 1, S["run"], 10, 0))


def test_the_weekly_ranking_keeps_each_ones_best():
    cart, db, clock = Setup()
    A = Ride(cart, clock, uid=1, score=400, name="Ana")
    assert A["top_of_week"]
    B = Ride(cart, clock, uid=2, score=900, stations=2, name="Bea")
    assert B["top_of_week"]
    Again = Ride(cart, clock, uid=1, score=200, name="Ana")  # worse than her best: the ranking keeps 400
    assert not Again["week_best"] and not Again["top_of_week"]
    R = Run(cart.State(G, 1))["ranking"]
    assert [(r["name"], r["score"]) for r in R] == [("Bea", 900), ("Ana", 400)]
    Mine = Ride(cart, clock, uid=2, score=1000, stations=2, name="Bea")
    assert Mine["week_best"] and not Mine["top_of_week"]  # already first: no new announcement


def test_the_website_routes():
    client, db = Web()
    client.app.state.backend.cart = C.Cart(db, EconomyService(db), rng=random.Random(2))
    S = client.get("/api/plaza/cart").json()
    assert S["cap"] == C.CAP and S["best"] == 0 and S["ranking"] == []
    R = client.post("/api/plaza/cart/start", json={}).json()
    assert R["run"] and isinstance(R["seed"], int)
    Out = client.post("/api/plaza/cart/finish", json={"run": R["run"], "score": 0, "stations": 0}).json()
    assert Out["coins"] == 0
    assert client.post("/api/plaza/cart/nada", json={}).status_code == 404
