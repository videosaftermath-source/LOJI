import os

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")

from datetime import datetime, timedelta, timezone

from core.web.gacha import Art
from tests.web.test_app import G, Login, Setup
from tests.web.test_casino import Balance, Rich

O = {"origin": "https://loji.test"}


def Start(balance=10_000, banner=True):
    client, db, app = Setup()
    Rich(db, balance=balance)
    client.__enter__()
    Login(client)
    eco = app.state.eco
    B = None
    if banner:
        async def Make():
            await eco.pets.SeedStarter(G)
            now = datetime.now(timezone.utc)
            b = await eco.gacha.Create(G, {"name": "Año Nuevo", "description": "Dragones", "cost": 100,
                                           "start": now - timedelta(minutes=1), "end": now + timedelta(days=7)})
            await eco.gacha.AddPrizes(G, b["banner_id"], [{"type": "pet", "ref": "DRAGON", "rarity": "legendary"},
                                                          {"type": "pet", "ref": "OWL", "rarity": "epic"}])
            await eco.gacha.FillMissing(G, b["banner_id"])
            return await eco.gacha.SetEnabled(G, b["banner_id"], True)
        B = client.portal.call(Make)
    return client, db, app, B


def test_lobby_shows_banners_prizes_and_pity():
    client, db, app, B = Start()
    L = client.get("/api/gacha").json()
    assert L["enabled"] and L["balance"] == 10_000 and L["cooldown"] == 8
    assert abs(sum(L["rates"].values()) - 1) < 1e-9
    (b,) = L["banners"]
    assert b["id"] == B["banner_id"] and b["cost"] == 100 and b["name"] == "Año Nuevo"
    assert [P["rarity"] for P in b["pool"]][0] == "legendary"  # best first
    dragon = b["pool"][0]
    assert dragon["type"] == "pet" and dragon["art"] == "/gacha/dragon.png" and dragon["subtitle"].startswith("Mascota")
    assert b["pity"]["legendary"] == 0 and b["pity"]["hard_pity"] == 90 and b["pity"]["epic_pity"] == 10


def test_pull_x10_charges_and_returns_cards():
    client, db, app, B = Start()
    R = client.post(f"/api/gacha/{B['banner_id']}", json={"count": 10}, headers=O)
    assert R.status_code == 200, R.text
    D = R.json()
    assert D["paid"] == 1000 and len(D["results"]) == 10 and D["pity"]["total"] == 10
    assert any(C["rarity"] in ("epic", "legendary") for C in D["results"])  # epic or better every 10
    assert D["balance"] == Balance(db)
    assert all(C["art"] and C["name"] for C in D["results"])
    assert app.state.pulled == [(10, 10)]
    assert len(client.get("/api/gacha").json()["history"]) == 10


def test_cooldown_bad_count_and_money():
    client, db, app, B = Start(balance=150)
    assert client.post(f"/api/gacha/{B['banner_id']}", json={"count": 3}, headers=O).status_code == 400
    R = client.post(f"/api/gacha/{B['banner_id']}", json={"count": 10}, headers=O)
    assert R.status_code == 400 and "No te alcanza" in R.json()["error"]
    assert client.post(f"/api/gacha/{B['banner_id']}", json={"count": 1}, headers=O).status_code == 200
    R = client.post(f"/api/gacha/{B['banner_id']}", json={"count": 1}, headers=O)
    assert R.status_code == 400 and "Espera" in R.json()["error"]


def test_unknown_banner():
    client, db, app, B = Start(banner=False)
    assert client.get("/api/gacha").json()["banners"] == []
    R = client.post("/api/gacha/nope", json={"count": 1}, headers=O)
    assert R.status_code == 400 and Balance(db) == 10_000


def test_art():
    assert Art("🦊").endswith("Fox/3D/fox_3d.png")
    assert "Black%20cat" in Art("🐈‍⬛")
    assert Art("<a:baile:42>") == "https://cdn.discordapp.com/emojis/42.gif?size=256"
    assert Art("no-emoji", "🪙").endswith("coin_3d.png")
