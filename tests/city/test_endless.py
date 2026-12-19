"""The endless mode of the ramen stall and Atrapabolsas: no end but mistakes or lives, 70% of the pay, the same daily
limit, and a weekly ranking from its score."""

import random

from core.city import endless as EN
from core.city import ramen as RA
from core.city import sacks as SK
from core.economy.service import EconomyService
from tests.city.test_city import G, Balance, Run, Web
from tests.city.test_ramen import Clock


def Setup(kind):
    _, db = Web()
    clock = Clock()
    return kind(db, EconomyService(db), rng=random.Random(1), clock=clock), db, clock


def Play(game, clock, log, uid=1, mode="infinito", name=None):
    S = Run(game.Start(G, uid, mode))
    assert S["mode"] == mode
    clock.t += len(log) * 2
    Id = S.get("shift") or S.get("game")
    return Run(game.Finish(G, uid, Id, log, name=name or f"user{uid}"))


def test_ramen_endless_goes_past_forty_bowls():
    assert not RA.Valid("O" * 60) and RA.Valid("O" * 60, True)
    assert RA.Valid("O" * 60 + "XXXXX", True) and not RA.Valid("XXXXXO", True)
    ramen, db, clock = Setup(RA.Ramen)
    Out = Play(ramen, clock, "O" * 60 + "XXXXX")
    assert Out["bowls"] == 60 and Out["earned"] == int(RA.Coins("O" * 60) * EN.RATE)
    assert Out["coins"] == min(Out["earned"], RA.CAP) == Balance(db, 1)
    assert Out["endless_best"] == 60 and Out["new_best"] and Out["week_best"] and Out["top_of_week"]
    assert Out["ranking"][0]["score"] == 60 and Out["ranking"][0]["name"] == "user1"
    # the normal mode's best isn't touched, and the bowls count for the Chef medal
    Doc = Run(db["plaza_ramen"].find_one({"_id": f"{G}:1"}))
    assert Doc.get("best", 0) == 0 and Doc["bowls"] == 60


def test_the_endless_mode_pays_less_than_the_normal_one():
    Log = "O" * 30 + "X"
    assert int(RA.Coins(Log) * 0.7) < RA.Coins(Log)
    ramen, db, clock = Setup(RA.Ramen)
    Normal = Play(ramen, clock, Log, mode="normal")
    Endless = Play(ramen, clock, Log)
    assert Endless["coins"] == int(Normal["coins"] * 0.7)
    assert "ranking" not in Normal and Normal["best"] == Normal["earned"]


def test_the_endless_mode_shares_the_daily_limit():
    ramen, db, clock = Setup(RA.Ramen)
    for _ in range(4):
        Play(ramen, clock, "O" * 40, mode="normal")
    assert Balance(db, 1) == RA.CAP
    Out = Play(ramen, clock, "O" * 100 + "XXXXX")
    assert Out["coins"] == 0 and Out["ranking"][0]["score"] == 100  # no coins, but it still counts for the ranking


def test_the_weekly_ranking():
    ramen, db, clock = Setup(RA.Ramen)
    Play(ramen, clock, "O" * 20 + "XXXXX", uid=1)
    Out = Play(ramen, clock, "O" * 25 + "XXXXX", uid=2)
    assert Out["top_of_week"] and [R["id"] for R in Out["ranking"]] == ["2", "1"]
    Out = Play(ramen, clock, "O" * 10 + "XXXXX", uid=1)  # worse than their own: nothing changes
    assert not Out["week_best"] and not Out["top_of_week"] and Out["ranking"][1]["score"] == 20
    Out = Play(ramen, clock, "O" * 30 + "XXXXX", uid=2)  # beating themselves isn't a new leader
    assert Out["week_best"] and not Out["top_of_week"]
    State = Run(ramen.State(G, 1))
    assert State["week_best"] == 20 and State["ranking"][0]["score"] == 30 and State["endless_rate"] == EN.RATE


def EndlessCart(n, peach=False):
    Goal = SK.Goal(n)
    return "B" * 5 + ("+" if peach else "") + "B" * (Goal - 5) + "C"


def test_sacks_endless_keeps_sending_carts():
    Log = "".join(EndlessCart(I, peach=SK.HasPeach(I, True)) for I in range(8)) + "XXX"
    assert not SK.Valid(Log) and SK.Valid(Log, True)
    assert SK.Goal(7) == SK.GOALS[-1] and SK.Bonus(7) == SK.CART_BONUS[-1]
    assert not SK.Valid(EndlessCart(0) + EndlessCart(1) + EndlessCart(2) + EndlessCart(3, peach=True), True)  # no peach in the 4th
    assert not SK.Valid("XXXB", True)  # nothing after the last life
    sacks, db, clock = Setup(SK.Sacks)
    Out = Play(sacks, clock, Log)
    Sacks_ = Log.count("B")
    Full = int(Sacks_ * SK.PER_SACK) + sum(SK.CART_BONUS) + 3 * SK.CART_BONUS[-1]
    assert Out["earned"] == int(Full * EN.RATE) == SK.Coins(Log, True)
    assert Out["coins"] == Balance(db, 1) and not Out["won"] and Out["sacks"] == Sacks_
    assert Out["ranking"][0]["score"] == Sacks_ and Out["endless_best"] == Sacks_


def test_each_game_has_its_own_ranking():
    _, db = Web()
    clock = Clock()
    ramen = RA.Ramen(db, EconomyService(db), rng=random.Random(1), clock=clock)
    sacks = SK.Sacks(db, EconomyService(db), rng=random.Random(2), clock=clock)
    Play(ramen, clock, "O" * 12 + "XXXXX")
    assert Run(sacks.State(G, 1))["ranking"] == []
