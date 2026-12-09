"""Medals (core/medals.py): progress, tiers, coins once, the first check without coins, featured medals."""

import os

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")

import json
from datetime import datetime, timedelta, timezone

from core import medal_art as ART
from core import medals as MD
from core.economy.constants import USERS
from core.economy.service import EconomyService
from tests.city.test_city import G, Balance, Member, Rich, Run
from tests.economy.fakes import DB

LEVELS = {"roles": [{"role": 1, "xp": 10}, {"role": 2, "xp": 500}, {"role": 3, "xp": 5000}]}


def Setup():
    db = DB()
    eco = EconomyService(db)
    Rich(db, 1, 1000)
    return db, MD.Medals(db, eco)


def Joined(days):
    M = Member(1)
    M.joined_at = datetime.now(timezone.utc) - timedelta(days=days)
    return M


def test_reached_counts_tiers_in_order():
    M = MD.BY_ID["pescador"]
    assert MD.Reached(M, 0) == 0 and MD.Reached(M, 25) == 1 and MD.Reached(M, 999) == 2 and MD.Reached(M, 5000) == 3
    assert MD.Reached(MD.BY_ID["fiestero"], 20, (True, True, False)) == 2
    assert MD.Reward("pescador", 0, 3) == 2300 and MD.Reward("pescador", 1, 2) == 600 and MD.Reward("booster", 0, 1) == 1500


def test_first_check_gives_old_medals_without_coins_then_pays_new_ones():
    db, Md = Setup()
    db.db["plaza_fishing"].insert_one({"_id": f"{G}:1", "caught": 30})
    Out = Run(Md.Check(Joined(40), LEVELS, False))
    assert Out["new"] == [] and Out["doc"]["tiers"] == {"pescador": 1, "veterano": 1} and Balance(db, 1) == 1000
    db.db["plaza_fishing"].update_one({"_id": f"{G}:1"}, {"$set": {"caught": 300}})
    Out = Run(Md.Check(Joined(40), LEVELS, False))
    assert Out["new"] == [("pescador", 2)] and Balance(db, 1) == 1600
    assert Run(Md.Check(Joined(40), LEVELS, False))["new"] == [] and Balance(db, 1) == 1600  # once


def test_every_source_is_read():
    db, Md = Setup()
    K = f"{G}:1"
    db.db["levels"].insert_many([{"_id": K, "guild_id": G, "user_id": 1, "xp": 6000, "messages": 1200}] +
                                [{"_id": f"{G}:{i}", "guild_id": G, "user_id": i, "xp": 10_000 + i} for i in range(100, 112)])
    db.db["profile_cards"].insert_one({"_id": K, "karma": 55})
    db.db[USERS].update_one({"guild_id": G, "user_id": 1}, {"$set": {"activity": {"streak": 8}, "casino": {"games": 1200}, "gacha": {"pulls": 40}}})
    db.db["eco_pulls"].insert_many([{"guild_id": G, "user_id": 1} for _ in range(55)])  # the last 90 days: more than the counter
    db.db["events"].insert_many([{"guild_id": G, "participants": [1], "status": "done", "winners": [1]} for _ in range(3)] +
                                [{"guild_id": G, "participants": [1], "status": "draft"}])
    db.db["city_avatars"].insert_one({"_id": K, "owned": ["camiseta-basica-gris", "chaqueta-tang", "smoking-noir"]})
    db.db["city_plots"].insert_one({"guild_id": G, "user_id": 1, "plot": "xicheng-1", "bought_at": datetime.now(timezone.utc) - timedelta(days=10)})
    db.db["plaza_cart"].insert_one({"_id": K, "best": 6000})
    db.db["plaza_ramen"].insert_one({"_id": K, "bowls": 60})
    for Day in ("2026-01-01", "2026-01-01", "2026-01-02"):
        Run(Md.Walked(G, 1, Day))
    P = Run(Md.Progress(Joined(1), LEVELS, True))
    assert P["charlatan"] == (1200, 1) and P["escalador"][:2] == (6000, 2)  # 12 people above: no gold
    assert P["querido"] == (55, 2) and P["madrugador"] == (8, 1) and P["fiestero"][:2] == (3, 1)
    assert P["moda"][:2] == (2, 0) and P["vecino"] == (10, 1) and P["maquinista"] == (6000, 2) and P["chef"] == (60, 1)
    assert P["paseante"] == (2, 0) and P["booster"] == (1, 1)
    assert P["tahur"] == (1200, 2) and P["coleccionista"] == (55, 1)


def test_featured_only_earned_and_at_most_five():
    db, Md = Setup()
    db.db["plaza_fishing"].insert_one({"_id": f"{G}:1", "caught": 30})
    Run(Md.Check(Joined(40), LEVELS, False))
    assert Run(Md.SetFeatured(Member(1), ["pescador", "chef", "staff:77", "staff:5"], [77])) == ["pescador", "staff:77"]
    try:
        Run(Md.SetFeatured(Member(1), ["pescador", "veterano", "staff:1", "staff:2", "staff:3", "staff:4"], [1, 2, 3, 4]))
        assert False
    except ValueError:
        pass
    Pub = MD.Public(db.db[MD.COLLECTION].find_one({}), {"pescador": (30, 1)}, False)
    Fish = next(M for M in Pub if M["id"] == "pescador")
    assert Fish["tier"] == 1 and Fish["next"] == 250 and Fish["featured"]
    assert next(M for M in Pub if M["id"] == "booster")["tier"] == 0


def test_the_art_has_every_medal_and_tier():
    with open(ART.OUT / "atlas.json") as f:
        Atlas = json.load(f)
    assert set(Atlas["medals"]) == set(MD.BY_ID)
    assert all(len(Atlas["medals"][M["id"]]) == len(M["tiers"]) for M in MD.MEDALS)
    Sheet, Now = ART.Build()
    assert Now == Atlas["medals"]  # the uploaded sheet matches the code (python -m core.medal_art)


def WebClient():
    from core.web.medals import WebMedals
    from tests.city.test_city import Web

    client, db = Web()

    async def levels():
        return LEVELS

    async def staff(member):
        return []

    Page = WebMedals(MD.Medals(db, EconomyService(db)), levels, lambda m: False, staff)
    client.app.state.backend.medals = Page
    client.app.state.backend.city.medal_page = Page
    return client, db


def test_the_website_shows_and_features_medals():
    client, db = WebClient()
    db.db["plaza_fishing"].insert_one({"_id": f"{G}:1", "caught": 30})
    Me = client.get("/api/me").json()["medals"]
    assert Me["max"] == MD.FEATURED and Me["rewards"] == list(MD.REWARDS)
    assert next(M for M in Me["list"] if M["id"] == "pescador")["tier"] == 1
    assert client.post("/api/me/medals", json={"featured": ["pescador", "chef"]}).json() == {"featured": ["pescador"]}
    assert client.post("/api/me/medals", json={"featured": "pescador"}).status_code == 400
    assert client.post("/api/me/medals", json={"featured": ["pescador"] * 6}).json() == {"featured": ["pescador"]}
    # A Vitrina de medallas shows the owner's featured medals
    Vitrina = Run(client.app.state.backend.city.Vitrina(1))
    assert [M["id"] for M in Vitrina] == ["pescador"]

