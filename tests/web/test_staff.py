import os

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")

from datetime import datetime, timedelta
from types import SimpleNamespace as NS

from fastapi.testclient import TestClient

from core import levels as L
from core.web.app import SECRET_HEADER, Backend, CreateApp
from core.web.settings import WebSettings
from core.web.staff import WebStaff
from tests.economy.fakes import DB
from tests.web.test_app import SECRET, Avatar, Login, OAuth

G = 1
STAFF, ADMIN, MOD, SENIOR, MEDAL, SPECIAL = 100, 200, 400, 500, 600, 700


class Role:
    def __init__(self, id, name, position, color=0):
        self.id, self.name, self.position, self.colour = id, name, position, NS(value=color)
        self.display_icon, self.unicode_emoji = None, "🏅"

    def __le__(self, other):
        return self.position <= other.position


ROLES = {
    STAFF: Role(STAFF, "Staff", 1), ADMIN: Role(ADMIN, "Admin", 9), MOD: Role(MOD, "ᗜ· Moderador ,🏯", 3, 0xE0242F),
    SENIOR: Role(SENIOR, "Moderador Senior", 5), MEDAL: Role(MEDAL, "Medalla de Oro", 2), SPECIAL: Role(SPECIAL, "Especial", 2),
}


def Member(id, roles=(), admin=False, name=None):
    return NS(id=id, display_name=name or f"user{id}", display_avatar=Avatar(), roles=[ROLES[r] for r in roles],
              guild_permissions=NS(administrator=admin), bot=False, joined_at=None)


class Guild:
    id, name = G, "LOJI"

    def __init__(self, members):
        self.members = members

    def get_member(self, id):
        return next((M for M in self.members if M.id == id), None)

    def get_role(self, id):
        return ROLES.get(id)


def Setup(user_id, modules=None, advanced=None):
    db = DB()
    members = [
        Member(10, name="Visitante"),
        Member(11, [STAFF, MOD], name="Ana"),
        Member(12, [ADMIN, SENIOR], name="Bea"),
        Member(13, [STAFF, MOD, MEDAL, SPECIAL], name="Carla"),
    ]
    guild = Guild(members)
    for M in members:
        M.guild = guild
    config = {
        "Permissions": {"staffrole": [STAFF], "adminrole": [ADMIN]},
        "Modules": modules if modules is not None else {m: True for m in ("Quota", "infractions", "LOA", "promotions", "suspensions")},
        "Message Quota": {"quota": 50},
    }
    if advanced:
        config["Advanced Permissions"] = advanced
    db.db["mail_config"].insert_one({"_id": G, "profile_roles": [MOD, SENIOR], "medal_roles": [MEDAL], "offices": {}, "departments": []})

    async def member(uid):
        return guild.get_member(uid)

    async def cfg():
        return config

    async def lv():
        return L.SETTINGS

    staff = WebStaff(db, lambda: guild, member, cfg)
    app = CreateApp(WebSettings(SECRET, "cid", "csecret", "https://loji.test", G), db,
                    Backend(lambda: guild, member, cfg, lv, staff=staff), OAuth(user_id))
    client = TestClient(app, base_url="https://loji.test", headers={SECRET_HEADER: SECRET})
    Login(client)
    return client, db


def Seed(db):
    Now = datetime.now()
    I = db.db["infractions"]
    I.insert_one({"guild_id": G, "staff": 11, "management": 12, "action": "Warning", "reason": "Spam", "notes": "interno",
                  "random_string": "A1", "timestamp": Now, "annonymous": True})
    I.insert_one({"guild_id": G, "staff": 13, "management": 12, "action": "Strike", "reason": "Tarde", "notes": "x",
                  "random_string": "B2", "timestamp": Now - timedelta(days=1), "voided": True})
    I.insert_one({"guild_id": G, "staff": 13, "management": 12, "action": "Strike", "reason": "Espera", "random_string": "C3",
                  "timestamp": Now, "ApprovalStatus": True})  # waiting for approval: not an infraction yet
    db.db["loa"].insert_one({"guild_id": G, "user": 13, "LoaID": "L1", "request": False, "active": True, "reason": "Viaje",
                          "start_time": Now - timedelta(days=1), "end_time": Now + timedelta(days=3), "Accepted": {"user": 12}})
    db.db["loa"].insert_one({"guild_id": G, "user": 11, "LoaID": "L2", "request": True, "active": False, "reason": "Exámenes",
                          "start_time": Now + timedelta(days=2), "end_time": Now + timedelta(days=4)})
    db.db["loa"].insert_one({"guild_id": G, "user": 11, "LoaID": "L0", "request": False, "active": False, "reason": "Antes",
                          "start_time": Now - timedelta(days=40), "end_time": Now - timedelta(days=35)})
    db.db["promotions"].insert_one({"guild_id": G, "staff": 12, "management": 12, "new": SENIOR, "previous": MOD,
                                 "reason": "Gran trabajo", "random_string": "P1", "timestamp": Now})
    db.db["Suspensions"].insert_one({"guild_id": G, "staff": 11, "active": True, "reason": "Pausa", "notes": "N/A",
                                  "start_time": Now, "end_time": Now + timedelta(days=2)})
    db.db["messages"].insert_many([{"guild_id": G, "user_id": 11, "message_count": 60}, {"guild_id": G, "user_id": 13, "message_count": 5}])
    db.db["feedback"].insert_many([{"guild_id": G, "staff": 11, "rating": 9, "feedback": "Muy amable", "date": 1_700_000_000},
                                {"guild_id": G, "staff": 11, "rating": 7, "feedback": "", "date": 1_700_000_100}])
    db.db["StaffProfiles"].insert_one({"guild_id": G, "staff": 11, "rank": MOD, "since": Now - timedelta(days=70), "specialty": "Soporte"})


def test_only_staff_get_in():
    client, db = Setup(10)
    R = client.get("/api/staff")
    assert R.status_code == 403 and "staff" in R.json()["error"]
    assert client.get("/api/staff/members/11").status_code == 403


def test_overview_for_staff():
    client, db = Setup(11)
    Seed(db)
    D = client.get("/api/staff").json()
    assert D["can"] == {"quota": True, "infractions": False, "loa_active": True, "loa_pending": True,
                        "loa_history": True, "promotions": True, "suspensions": False}
    assert [G["rank"]["name"] for G in D["team"]] == ["Moderador Senior", "Moderador"]  # highest first, names cleaned
    Mods = D["team"][1]["members"]
    assert [M["name"] for M in Mods] == ["Ana", "Carla"] and [M["loa"] for M in Mods] == [False, True]
    assert D["stats"] == {"staff": 3, "loa": 1, "suspended": None, "infractions": None}
    assert D["team"][1]["rank"]["color"] == "#e0242f"


def test_admin_sees_everything():
    client, db = Setup(12)
    Seed(db)
    D = client.get("/api/staff").json()
    assert all(D["can"].values()) and D["stats"]["suspended"] == 1 and D["stats"]["infractions"] == 1
    Rows = client.get("/api/staff/infractions").json()["rows"]
    assert [R["id"] for R in Rows] == ["A1"]  # voided and waiting-for-approval ones are left out
    assert Rows[0]["notes"] == "interno" and Rows[0]["by"]["name"] == "Bea"
    assert [R["id"] for R in client.get("/api/staff/infractions?scope=voided").json()["rows"]] == ["B2"]
    assert len(client.get("/api/staff/infractions?scope=all").json()["rows"]) == 2
    S = client.get("/api/staff/suspensions").json()["rows"]
    assert S[0]["staff"]["name"] == "Ana" and S[0]["reason"] == "Pausa"


def test_staff_see_their_own_infractions_only():
    client, db = Setup(11)
    Seed(db)
    assert client.get("/api/staff/infractions").status_code == 403
    assert client.get("/api/staff/infractions?staff=13").status_code == 403
    assert client.get("/api/staff/suspensions").status_code == 403
    Rows = client.get("/api/staff/infractions?staff=11").json()["rows"]
    assert Rows[0]["id"] == "A1" and Rows[0]["by"] is None and Rows[0]["notes"] is None  # anonymous; notes are for admins


def test_advanced_permissions_and_modules_win():
    # A command with its own roles: only those roles count, even for admins (same as the bot).
    client, db = Setup(12, advanced={"infraction list": [SPECIAL]})
    assert client.get("/api/staff/infractions").status_code == 403
    client, db = Setup(13, advanced={"infraction list": [SPECIAL]})
    assert client.get("/api/staff/infractions").status_code == 200
    # Module off: nobody sees it.
    client, db = Setup(12, modules={"LOA": True})
    D = client.get("/api/staff").json()
    assert D["can"]["loa_active"] and not D["can"]["infractions"] and not D["can"]["quota"]
    assert client.get("/api/staff/quota").status_code == 403


def test_quota():
    client, db = Setup(11)
    Seed(db)
    D = client.get("/api/staff/quota").json()
    Rows = {R["name"]: R for R in D["rows"]}
    assert Rows["Ana"]["status"] == "met" and Rows["Ana"]["position"] == 1 and Rows["Ana"]["quota"] == 50
    assert Rows["Carla"]["reduction"] > 0  # her LOA takes days off this week's quota
    assert Rows["Bea"]["messages"] == 0 and Rows["Bea"]["status"] in ("behind", "loa")
    assert "Visitante" not in Rows and D["me"]["name"] == "Ana"


def test_loa_and_promotions():
    client, db = Setup(11)
    Seed(db)
    D = client.get("/api/staff/loa").json()
    assert [X["id"] for X in D["active"]] == ["L1"] and [X["id"] for X in D["pending"]] == ["L2"]
    assert [X["id"] for X in D["history"]] == ["L0"]  # only your own past ones
    P = client.get("/api/staff/promotions").json()["rows"]
    assert P[0]["new"]["name"] == "Moderador Senior" and P[0]["previous"]["name"] == "Moderador"


def test_profile():
    client, db = Setup(11)
    Seed(db)
    D = client.get("/api/staff/members/11").json()
    assert D["rank"]["name"] == "Moderador" and D["specialty"] == "Soporte" and D["since"]
    assert D["rating"]["average"] == 8.0 and D["rating"]["count"] == 2 and D["rating"]["recent"][0]["comment"] is None
    assert D["quota"]["messages"] == 60 and D["infractions"][0]["by"] is None
    C = client.get("/api/staff/members/13").json()
    assert C["medals"]["have"][0]["name"] == "Medalla de Oro" and C["medals"]["total"] == 1
    assert C["infractions"] is None  # someone else's: admins only
    assert client.get("/api/staff/members/10").status_code == 404  # not staff
