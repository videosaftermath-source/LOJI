"""The Mascotas tab (core/web/pets.py): your gacha pets, care, selling and repeated cards."""

import os

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")

from core.economy.constants import USERS
from core.web.pets import WebPets
from tests.web.test_app import G, Login, Setup
from tests.web.test_casino import Balance, Rich

O = {"origin": "https://loji.test"}


def Start(balance=10_000):
    client, db, app = Setup()
    Rich(db, balance=balance)
    client.__enter__()
    Login(client)
    eco = app.state.eco

    async def cfg():
        from core.economy.config import Merge
        from core.economy.constants import DEFAULT_CONFIG
        return Merge(DEFAULT_CONFIG, {})

    app.state.backend.pets = WebPets(eco, cfg)

    async def Seed():
        await eco.pets.SeedStarter(G)
        await eco.pets.Grant(G, 10, "HAMSTER", "test", await cfg())
        await eco.pets.Grant(G, 10, "DRAGON", "test", await cfg())
        await eco.pets.Grant(G, 10, "DRAGON", "test", await cfg())  # a card
    client.portal.call(Seed)
    return client, db, app


def test_the_tab_lists_pets_and_cards():
    client, _, _ = Start()
    L = client.get("/api/pets").json()
    assert L["enabled"] and L["prices"] == {"food": 60, "play": 40}
    assert [P["species_id"] for P in L["pets"]] == ["HAMSTER", "DRAGON"]  # the active one first
    ham, dragon = L["pets"]
    assert ham["active"] and ham["art"] == "/gacha/hamster.png" and ham["pixel"] and ham["sell"] == 150
    assert dragon["sell"] == 4000 and dragon["evolve"] is None
    assert ham["evolve"]["name"] == "Castor Obrero" and ham["evolve"]["level"] == 10
    (card,) = L["cards"]
    assert card == {**card, "species_id": "DRAGON", "count": 1, "price": 1600, "owned": True}
    assert {F["id"] for F in L["foods"]} >= {"fresa", "brocoli"}


def test_feeding_and_playing_any_pet():
    client, db, _ = Start()
    L = client.get("/api/pets").json()
    dragon = L["pets"][1]["id"]
    assert client.post("/api/pets/food", json={"pet": dragon, "food": "fresa"}, headers=O).status_code == 400  # full
    db.db["eco_pets"].update_one({"pet_id": dragon}, {"$set": {"hunger": 20.0, "happiness": 20.0}})
    R = client.post("/api/pets/food", json={"pet": dragon, "food": "fresa"}, headers=O)
    assert R.status_code == 200 and R.json()["done"]["gained"] >= 0
    assert Balance(db) == 10_000 - 60
    assert client.post("/api/pets/food", json={"pet": dragon, "food": "fresa"}, headers=O).status_code == 400  # wait
    assert client.post("/api/pets/play", json={"pet": dragon}, headers=O).status_code == 200
    assert client.post("/api/pets/food", json={"pet": dragon, "food": "pizza"}, headers=O).status_code == 400
    assert client.post("/api/pets/nope", json={}, headers=O).status_code == 404


def test_selling_a_pet_and_cards():
    client, db, _ = Start()
    L = client.get("/api/pets").json()
    ham, dragon = L["pets"]
    assert client.post("/api/pets/sell", json={"pet": ham["id"]}, headers=O).status_code == 400  # the active one
    R = client.post("/api/pets/cards-sell", json={"species": "DRAGON", "count": 1}, headers=O).json()
    assert R["done"]["paid"] == 1600 and R["cards"] == []
    R = client.post("/api/pets/sell", json={"pet": dragon["id"]}, headers=O).json()
    assert R["done"]["paid"] == 4000 and len(R["pets"]) == 1
    assert Balance(db) == 10_000 + 1600 + 4000


def test_giving_cards_to_the_pet():
    client, db, _ = Start()
    R = client.post("/api/pets/cards-use", json={"species": "DRAGON", "count": 1}, headers=O).json()
    assert R["done"]["gained"] == 150 and R["cards"] == []
    assert client.post("/api/pets/cards-use", json={"species": "DRAGON", "count": 1}, headers=O).status_code == 400
    assert client.post("/api/pets/cards-use", json={"species": "DRAGON", "count": 0}, headers=O).status_code == 400


def test_rename_and_make_active():
    client, _, _ = Start()
    dragon = client.get("/api/pets").json()["pets"][1]["id"]
    R = client.post("/api/pets/rename", json={"pet": dragon, "name": "  Shen @long "}, headers=O).json()
    assert R["done"]["name"] == "Shen long"
    R = client.post("/api/pets/active", json={"pet": dragon}, headers=O).json()
    assert R["pets"][0]["id"] == dragon and R["pets"][0]["active"]
