import os

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")

import pytest

from core.economy.constants import LEDGER, USERS
from tests.web.test_app import G, Login, Setup


def Rich(db, uid=10, balance=10_000):
    db.db[USERS].insert_one({"guild_id": G, "user_id": uid, "balance": balance})


def Balance(db, uid=10):
    return db.db[USERS].find_one({"guild_id": G, "user_id": uid})["balance"]


def test_lobby_uses_the_bot_settings():
    client, db, _ = Setup()
    Rich(db)
    Login(client)
    L = client.get("/api/casino").json()
    assert L["enabled"] and L["balance"] == 10_000
    assert L["games"]["slots"]["edge"] == 0.08  # the deluxe machine's settings
    assert L["games"]["coinflip"]["max"] == 3_000  # the global bet cap applies
    assert L["games"]["slots"]["paytable"][0] == {"symbol": "seven", "three": pytest.approx(L["games"]["slots"]["paytable"][0]["three"]), "two": L["games"]["slots"]["paytable"][0]["two"]}
    assert {g["id"] for g in L["soon"]} >= {"crash", "blackjack"}


@pytest.mark.parametrize("game,body", [
    ("slots", {"amount": 100}),
    ("coinflip", {"amount": 100, "side": "cara"}),
    ("roulette", {"amount": 100, "bet": "rojo"}),
    ("roulette", {"amount": 100, "bet": "17"}),
])
def test_play_moves_money_through_the_economy(game, body):
    client, db, app = Setup()
    Rich(db)
    Login(client)
    R = client.post(f"/api/casino/{game}", json=body, headers={"origin": "https://loji.test"})
    assert R.status_code == 200, R.text
    D = R.json()
    assert D["bet"] == 100 and D["balance"] == 10_000 - 100 + D["payout"] == Balance(db)
    Kinds = [E["kind"] for E in db.db[LEDGER].find({"user_id": 10})]
    assert "bet" in Kinds and (("payout" in Kinds) == (D["payout"] > 0))
    assert app.state.played == [10]
    assert client.get("/api/casino").json()["recent"][0]["game"] == game


def test_results_are_consistent():
    client, db, _ = Setup()
    Rich(db, balance=1_000_000)
    Login(client)
    for _ in range(3):
        D = client.post("/api/casino/coinflip", json={"amount": 50, "side": "cruz"}).json()
        if "error" in D:  # cooldown
            break
        assert (D["payout"] > 0) == (D["landed"] == "cruz")


def test_cooldown_and_limits():
    client, db, _ = Setup()
    Rich(db)
    Login(client)
    assert client.post("/api/casino/slots", json={"amount": 100}).status_code == 200
    R = client.post("/api/casino/slots", json={"amount": 100})
    assert R.status_code == 400 and "Espera" in R.json()["error"]
    assert "mínima" in client.post("/api/casino/coinflip", json={"amount": 1, "side": "cara"}).json()["error"]


def test_not_enough_money():
    client, db, _ = Setup()
    Rich(db, balance=30)
    Login(client)
    R = client.post("/api/casino/roulette", json={"amount": 500, "bet": "negro"})
    assert R.status_code == 400 and "No te alcanza" in R.json()["error"]
    assert Balance(db) == 30


def test_bad_choices_take_no_money():
    client, db, _ = Setup()
    Rich(db)
    Login(client)
    assert client.post("/api/casino/coinflip", json={"amount": 100, "side": "canto"}).status_code == 400
    assert client.post("/api/casino/roulette", json={"amount": 100, "bet": "azul"}).status_code == 400
    assert client.post("/api/casino/poker", json={"amount": 100}).status_code == 404
    assert client.post("/api/casino/slots", json=[1]).status_code == 400
    assert Balance(db) == 10_000


def test_economy_disabled():
    client, db, _ = Setup(economy_on=False)
    Rich(db)
    Login(client)
    assert client.post("/api/casino/slots", json={"amount": 100}).status_code == 403


def test_needs_login():
    client, _, _ = Setup()
    assert client.post("/api/casino/slots", json={"amount": 100}).status_code == 401
