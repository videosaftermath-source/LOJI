import os

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")

import random
import time

from core.economy.casino import CrashSeconds, Winnings
from core.economy.constants import LEDGER
from core.web import live as L
from tests.web.test_app import Login, Setup
from tests.web.test_casino import Balance, Rich

O = {"origin": "https://loji.test"}


def Start(seed=1, balance=10_000):
    client, db, app = Setup()
    Rich(db, balance=balance)
    client.__enter__()  # one event loop for the whole test, so the games' clocks keep running
    Login(client)
    casino = app.state.backend.casino
    casino.eco.casino.rng = random.Random(seed)
    return client, db, app, casino


def Live(casino, game):
    return next(V for (_, _, G), V in casino.live.items() if G == game)


def Post(client, game, **body):
    return client.post(f"/api/casino/{game}", json=body, headers=O)


def test_lobby_lists_every_game():
    client, db, app, _ = Start()
    L_ = client.get("/api/casino").json()
    assert set(L_["games"]) == {"slots", "coinflip", "roulette", "race", "crash", "blackjack", "mines", "hilo"}
    assert L_["soon"] == [] and L_["live"] == []
    assert L_["games"]["mines"]["max_multiplier"] == 100 and L_["games"]["mines"]["tiles"] == 20
    assert len(L_["games"]["race"]["horses"]) == 5


def test_blackjack_hides_the_dealer_card_until_the_end():
    for seed in range(50):
        client, db, app, casino = Start(seed)
        D = Post(client, "blackjack", amount=100).json()
        if D["active"]:
            break
    assert D["dealer"][1] is None and len(D["player"]) == 2 and D["balance"] == 9_900
    assert client.get("/api/casino").json()["live"] == ["blackjack"]
    S = client.get("/api/casino/blackjack/state").json()
    assert S["active"] and S["dealer"][1] is None
    D = Post(client, "blackjack", action="stand").json()
    assert not D["active"] and D["finished"] and None not in D["dealer"]
    assert D["balance"] == 9_900 + D["payout"] == Balance(db)
    assert app.state.played == [10]
    assert client.get("/api/casino").json()["recent"][0]["game"] == "blackjack"
    assert not casino.live and not casino.eco.casino.active


def test_blackjack_double_charges_the_extra_bet():
    for seed in range(50):
        client, db, app, casino = Start(seed)
        D = Post(client, "blackjack", amount=100).json()
        if D["active"]:
            break
    D = Post(client, "blackjack", action="double").json()
    assert D["doubled"] and D["finished"] and D["bet"] == 200
    assert Balance(db) == 10_000 - 200 + D["payout"]
    assert sum(E["amount"] for E in db.db[LEDGER].find({"user_id": 10, "kind": "bet"})) in (200, -200)


def test_blackjack_double_without_money():
    for seed in range(50):
        client, db, app, casino = Start(seed, balance=150)
        D = Post(client, "blackjack", amount=100).json()
        if D["active"]:
            break
    R = Post(client, "blackjack", action="double")
    assert R.status_code == 400 and "doblar" in R.json()["error"]
    assert Balance(db) == 50 and Live(casino, "blackjack")


def test_only_one_game_at_a_time():
    client, db, app, casino = Start()
    assert Post(client, "mines", amount=100, mines=3).json()["active"]
    casino.eco.casino.cooldowns.clear()
    R = Post(client, "mines", amount=100, mines=3)
    assert R.status_code == 400 and "en curso" in R.json()["error"]


def test_mines_cash_out_and_explode():
    client, db, app, casino = Start()
    D = Post(client, "mines", amount=100, mines=5).json()
    assert D["active"] and "bombs" not in D and D["revealed"] == []
    Game = Live(casino, "mines").state
    Safe = next(T for T in range(20) if T not in Game.bombs)
    D = Post(client, "mines", action="reveal", tile=Safe).json()
    assert D["revealed"] == [Safe] and D["multiplier"] > 1
    D = Post(client, "mines", action="cashout").json()
    assert D["finished"] and D["payout"] == Winnings(100, Game.Multiplier()) and len(D["bombs"]) == 5
    assert Balance(db) == 9_900 + D["payout"]

    casino.eco.casino.cooldowns.clear()
    Post(client, "mines", amount=100, mines=5)
    Bomb = min(Live(casino, "mines").state.bombs)
    D = Post(client, "mines", action="reveal", tile=Bomb).json()
    assert D["finished"] and D["exploded"] == Bomb and D["payout"] == 0
    assert Balance(db) == 9_900 + Winnings(100, Game.Multiplier()) - 100


def test_hilo_cash_out_right_away_returns_the_bet():
    client, db, app, casino = Start()
    D = Post(client, "hilo", amount=100).json()
    assert D["card"]["value"] and D["streak"] == 0
    D = Post(client, "hilo", action="cashout").json()
    assert D["payout"] == 100 and Balance(db) == 10_000


def test_hilo_guess():
    client, db, app, casino = Start()
    D = Post(client, "hilo", amount=100).json()
    Pick = "higher" if D["higher"]["chance"] >= D["lower"]["chance"] else "lower"
    D = Post(client, "hilo", action=Pick).json()
    if D["lost"]:
        assert D["payout"] == 0 and Balance(db) == 9_900
    else:
        assert D["streak"] == 1 and D["previous"] and D["multiplier"] > 1


def test_crash_cash_out_uses_the_bot_clock():
    client, db, app, casino = Start()
    D = Post(client, "crash", amount=100).json()
    assert D["active"] and "crash" not in D  # the explosion point never reaches the browser early
    Round = Live(casino, "crash").state
    Round.crash = 50.0
    Round.start = time.monotonic() - CrashSeconds(2.0)
    D = Post(client, "crash", action="cashout").json()
    assert D["finished"] and 2.0 <= D["cashed"] < 2.1 and D["payout"] == Winnings(100, D["cashed"])
    assert D["crash"] == 50.0 and Balance(db) == 9_900 + D["payout"]


def test_crash_auto_cash_out_and_explosion():
    client, db, app, casino = Start()
    Post(client, "crash", amount=100, auto=1.5)
    Round = Live(casino, "crash").state
    Round.crash = 3.0
    Round.start = time.monotonic() - CrashSeconds(4.0)
    D = Post(client, "crash", action="status").json()
    assert D["finished"] and D["cashed"] == 1.5 and D["payout"] == 150

    casino.eco.casino.cooldowns.clear()
    Post(client, "crash", amount=100)
    Round = Live(casino, "crash").state
    Round.crash = 1.2
    Round.start = time.monotonic() - CrashSeconds(1.3)
    D = Post(client, "crash", action="cashout").json()  # too late
    assert D["finished"] and D["cashed"] is None and D["payout"] == 0
    assert Balance(db) == 10_000 + 50 - 100
    # Asking again after the end still says how it went.
    assert Post(client, "crash", action="status").json()["crash"] == 1.2


def test_abandoned_games_end_by_themselves():
    client, db, app, casino = Start()
    Post(client, "hilo", amount=100)
    Live_ = Live(casino, "hilo")
    client.portal.call(casino.Expire, Live_, 0)
    assert Live_.settled and Balance(db) == 10_000  # cashed out with no guesses: the bet comes back
    assert not casino.eco.casino.active


def test_shutdown_settles_games_in_progress():
    client, db, app, casino = Start()
    Post(client, "mines", amount=100, mines=3)
    client.portal.call(casino.Close)
    assert not casino.live and Balance(db) == 10_000


def test_bad_options_take_no_money():
    client, db, app, casino = Start()
    assert "minas" in Post(client, "mines", amount=100, mines=0).json()["error"]
    assert "automático" in Post(client, "crash", amount=100, auto=0.5).json()["error"]
    assert Post(client, "race", amount=100, horse=9).status_code == 400
    assert Post(client, "hilo", action="higher").status_code == 409
    assert Balance(db) == 10_000


def test_race():
    client, db, app, casino = Start()
    D = Post(client, "race", amount=100, horse=4).json()
    assert D["winner"] in range(5) and len(D["frames"]) == 6
    assert D["payout"] == (Winnings(100, D["multiplier"]) if D["winner"] == 4 else 0)
    assert D["frames"][-1][D["winner"]] == max(D["frames"][-1])


def test_crash_round_rules():
    R = L.CrashRound(100, 0.1, crash=2.0, auto=None)
    R.start = time.monotonic() - CrashSeconds(1.5)
    assert not R.Due() and R.CashOut() and 1.5 <= R.cashed < 1.52
    R = L.CrashRound(100, 0.1, crash=2.0, auto=5.0)
    R.start -= CrashSeconds(2.5)
    assert R.Due() and R.Expire() and R.cashed is None and R.payout == 0


# ---------------- crash "wait": one request per rocket ----------------
def test_crash_wait_comes_back_when_it_explodes():
    client, db, app, casino = Start()
    Post(client, "crash", amount=100)
    Round = Live(casino, "crash").state
    Round.crash = 1.5
    Round.start = time.monotonic() - CrashSeconds(1.5) + 0.3  # explodes in 0.3 s
    T = time.monotonic()
    D = Post(client, "crash", action="wait").json()
    assert 0.2 < time.monotonic() - T < 2 and not D["active"] and D["crash"] == 1.5 and D["cashed"] is None
    assert Balance(db) == 9_900


def test_crash_wait_pays_the_auto_cash_out():
    client, db, app, casino = Start()
    Post(client, "crash", amount=100, auto=1.2)
    Round = Live(casino, "crash").state
    Round.crash = 40.0
    Round.start = time.monotonic() - CrashSeconds(1.2) + 0.2
    D = Post(client, "crash", action="wait").json()
    assert not D["active"] and D["cashed"] == 1.2 and Balance(db) == 9_900 + Winnings(100, 1.2)


def test_crash_wait_wakes_up_on_a_cash_out_and_gives_up_after_a_while(monkeypatch):
    from core.web import casino as WC

    client, db, app, casino = Start()
    Post(client, "crash", amount=100)
    Live_ = Live(casino, "crash")
    Live_.state.crash = 900.0

    async def Rearm():
        casino.Arm(Live_)  # its clock was set for the real explosion point

    client.portal.call(Rearm)
    monkeypatch.setattr(WC, "WAIT_MAX", 0.3)
    T = time.monotonic()
    D = Post(client, "crash", action="wait").json()
    assert 0.25 < time.monotonic() - T < 2 and D["active"] and "crash" not in D  # still flying: ask again

    monkeypatch.setattr(WC, "WAIT_MAX", 20.0)

    async def Both():
        import asyncio

        Waiting = asyncio.create_task(casino.Act(Live_.member, "crash", "wait", {}))
        await asyncio.sleep(0.2)
        await casino.Act(Live_.member, "crash", "cashout", {})
        return await asyncio.wait_for(Waiting, 2)

    D = client.portal.call(Both)
    assert not D["active"] and D["cashed"] and D["payout"] > 0
    # after the end, "wait" just says how it went
    assert Post(client, "crash", action="wait").json()["cashed"] == D["cashed"]
