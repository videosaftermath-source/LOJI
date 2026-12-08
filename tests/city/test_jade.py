"""Jade: bought with real money, only spent in the city, 1 jade = 1 coin, and never mixed with the coins."""

import pytest

from core.economy import jade as J
from core.economy.reset import ResetUser
from core.economy.service import EconomyService
from tests.city.test_city import G, Balance, Rich, Run, Web


def Give(client, uid, amount):
    return Run(J.For(client.city.city.eco).Add(G, uid, amount, "pago de prueba"))


def Jade(client, uid):
    return Run(J.For(client.city.city.eco).Balance(G, uid))


def test_wallet_adds_spends_and_never_goes_below_zero():
    _, db = Web()
    W = J.For(EconomyService(db))
    assert Run(W.Balance(G, 1)) == 0
    assert Run(W.Add(G, 1, 500, "compra")) == 500
    assert Run(W.Remove(G, 1, 200, "mueble")) == 300
    with pytest.raises(J.NotEnoughJade) as e:
        Run(W.Remove(G, 1, 301, "mueble"))
    assert e.value.balance == 300 and Run(W.Balance(G, 1)) == 300
    assert [E["amount"] for E in db.db[J.LEDGER].find({"user_id": 1})] == [500, -200]


def test_buy_a_plot_with_jade_and_get_jade_back():
    client, db = Web(booster=True)
    Rich(db, 1, balance=100)
    Give(client, 1, 5000)
    assert client.get("/api/city").json()["me"]["jade"] == 5000
    R = client.post("/api/city/buy", json={"plot": "fengtai-4", "pay": "jade"})
    assert R.status_code == 200, R.text
    assert R.json()["jade"] == 2000 and R.json()["balance"] == 100  # the coins are untouched
    Me = client.get("/api/city").json()["me"]
    assert Me["plots"][0]["pay"] == "jade"
    Out = client.post("/api/city/leave", json={"plot": "fengtai-4"}).json()
    assert Out["refund"] == 1500 and Out["pay"] == "jade" and Out["jade"] == 3500 and Balance(db, 1) == 100


def test_not_enough_jade_says_so_and_buys_nothing():
    client, db = Web(booster=True)
    Rich(db, 1)
    Give(client, 1, 10)
    R = client.post("/api/city/buy", json={"plot": "fengtai-4", "pay": "jade"})
    assert R.status_code == 402 and "Jade" in R.json()["error"]
    assert client.get("/api/city").json()["me"]["plots"] == [] and Balance(db, 1) == 20_000


def test_furniture_upgrade_and_clothes_with_jade():
    client, db = Web()
    Rich(db, 1)
    assert client.post("/api/city/buy", json={"plot": "guomao-1"}).status_code == 200  # with coins, as before
    Coins = Balance(db, 1)
    Give(client, 1, 30_000)
    R = client.post("/api/city/home/guomao-1/buy", json={"item": "tocadiscos", "pay": "jade"}).json()
    assert R["jade"] == 30_000 - 2500 and R["balance"] == Coins
    R = client.post("/api/city/home/guomao-1/upgrade", json={"pay": "jade"})
    assert R.status_code == 200, R.text
    assert R.json()["balance"] == Coins and R.json()["jade"] < 27_500
    client.get("/api/city/avatar")
    Item = next(C for C in client.get("/api/city/avatar").json()["catalog"] if C["line"] != "vibe")
    R = client.post("/api/city/avatar/buy", json={"item": Item["id"], "pay": "jade"}).json()
    assert R["balance"] == Coins and R["pay"] == "jade"
    H = client.get("/api/city/home/guomao-1").json()
    assert H["jade"] == Jade(client, 1) and H["balance"] == Coins


def test_jade_is_private_and_survives_an_economy_reset():
    client, db = Web()
    Rich(db, 1)
    Two, _ = Web(2, share=client)
    Give(client, 1, 700)
    assert client.get("/api/me").json()["jade"] == 700
    assert "jade" not in Two.get("/api/members/1").json()  # nobody else sees it
    Run(ResetUser(client.city.city.eco, G, 1, 99, "prueba"))
    assert Jade(client, 1) == 700  # it was paid for
