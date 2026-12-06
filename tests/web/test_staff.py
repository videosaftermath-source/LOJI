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


class Pic(Avatar):
    url = "https://cdn/avatar.png"


EVERYONE = Role(0, "@everyone", 0)


def Member(id, roles=(), admin=False, name=None):
    Roles = [ROLES[r] for r in roles]
    return NS(id=id, name=(name or f"user{id}").lower(), display_name=name or f"user{id}", display_avatar=Pic(), roles=Roles,
              guild_permissions=NS(administrator=admin), bot=False, joined_at=None,
              top_role=max(Roles, key=lambda R: R.position, default=EVERYONE))


class Guild:
    id, name = G, "LOJI"

    def __init__(self, members):
        self.members = members

    def get_member(self, id):
        return next((M for M in self.members if M.id == id), None)

    def get_role(self, id):
        return ROLES.get(id)


def Setup(user_id, modules=None, advanced=None, events=None, extra=None):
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
        "LOA": {"channel": 555},
    }
    if advanced:
        config["Advanced Permissions"] = advanced
    config.update(extra or {})
    db.db["mail_config"].insert_one({"_id": G, "profile_roles": [MOD, SENIOR], "medal_roles": [MEDAL], "offices": {}, "departments": []})

    async def member(uid):
        return guild.get_member(uid)

    async def cfg():
        return config

    async def lv():
        return L.SETTINGS

    staff = WebStaff(db, lambda: guild, member, cfg, (lambda *a: events.append(a)) if events is not None else None)
    app = CreateApp(WebSettings(SECRET, "cid", "csecret", "https://loji.test", G), db,
                    Backend(lambda: guild, member, cfg, lv, staff=staff), OAuth(user_id))
    client = TestClient(app, base_url="https://loji.test", headers={SECRET_HEADER: SECRET})
    Login(client)
    client.app_state = staff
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
    assert D["can"] == {"quota": True, "infractions": False, "loa_active": True, "loa_pending": True, "loa_history": True,
                        "loa_request": True, "loa_manage": True, "promotions": True, "suspensions": False,
                        "infraction_issue": False, "infraction_void": False, "promote": False}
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


O = {"origin": "https://loji.test"}


def test_request_an_loa_like_discord():
    events = []
    client, db = Setup(11, events=events)
    Body = {"days": 3, "reason": "Exámenes"}
    P = client.post("/api/staff/loa/preview", json=Body, headers=O).json()
    assert P["days"] == 3 and P["warnings"] == [] and db.db["loa"].count_documents({}) == 0  # the preview saves nothing
    assert client.post("/api/staff/loa", json=Body, headers=O).status_code == 400  # needs confirm
    R = client.post("/api/staff/loa", json={**Body, "confirm": True}, headers=O).json()
    Doc = db.db["loa"].find_one({"LoaID": R["id"]})
    assert Doc["request"] and not Doc["active"] and Doc["user"] == 11 and Doc["Source"] == "web" and Doc["reason"] == "Exámenes"
    assert (Doc["end_time"] - Doc["start_time"]).days == 3
    assert events == [("leave_request", Doc["_id"])]
    Mine = client.get("/api/staff/loa").json()["mine"]
    assert Mine["id"] == R["id"] and Mine["pending"]
    # Only one at a time, as in Discord.
    R = client.post("/api/staff/loa/preview", json=Body, headers=O)
    assert R.status_code == 409 and "pendiente" in R.json()["error"]
    # Cancelling goes through the same event as the Discord button.
    assert client.post("/api/staff/loa/cancel", headers=O).json()["ok"]
    assert events[-1] == ("leave_request_cancel", Doc["_id"])


def test_long_requests_carry_warnings_and_wait_between_tries():
    client, db = Setup(11)
    Start = (datetime.now() + timedelta(days=2)).date().isoformat()
    P = client.post("/api/staff/loa/preview", json={"days": 9, "reason": "Viaje", "start": Start}, headers=O).json()
    assert P["warnings"] and "**" not in P["warnings"][0] and P["start"].startswith(Start)
    R = client.post("/api/staff/loa", json={"days": 9, "reason": "Viaje", "start": Start, "confirm": True}, headers=O).json()
    assert db.db["loa"].find_one({"LoaID": R["id"]})["scheduled"]
    db.db["loa"].delete_many({})
    assert client.post("/api/staff/loa", json={"days": 2, "reason": "x", "confirm": True}, headers=O).status_code == 429


def test_bad_loa_requests():
    client, db = Setup(11)
    def Err(body):
        R = client.post("/api/staff/loa/preview", json=body, headers=O)
        assert R.status_code == 400, R.json()
        return R.json()["error"]
    assert "motivo" in Err({"days": 2, "reason": " "})
    assert "1 y 1000" in Err({"days": 0, "reason": "x"})
    assert "pasado" in Err({"days": 2, "reason": "x", "start": "2020-01-01"})
    assert "días" in Err({"reason": "x"})
    assert "largo" in Err({"days": 2, "reason": "x" * 501})


def test_loa_request_follows_permissions():
    client, db = Setup(10)  # not staff
    assert client.post("/api/staff/loa/preview", json={"days": 2, "reason": "x"}, headers=O).status_code == 403
    client, db = Setup(11, advanced={"loa request": [SPECIAL]})
    R = client.post("/api/staff/loa/preview", json={"days": 2, "reason": "x"}, headers=O)
    assert R.status_code == 403 and "/loa request" in R.json()["error"]
    assert not client.get("/api/staff").json()["can"]["loa_request"]
    client, db = Setup(11)
    assert client.post("/api/staff/loa/cancel", headers=O).status_code == 404


# ---------- phase 3: issuing and voiding infractions ----------

INF = {"Infraction": {"channel": 777}}


def Issue(client, **kw):
    Body = {"staff": "11", "action": "Warning", "reason": "Llegó tarde", "expiration": "7d", **kw}
    return client.post("/api/staff/infractions", json={**Body, "confirm": True}, headers=O)


def test_issue_an_infraction_like_discord():
    Events = []
    client, db = Setup(12, events=Events, extra=INF)
    Opt = client.get("/api/staff/infractions/options").json()
    assert "Warning" in [T["name"] for T in Opt["types"]]
    assert [P["id"] for P in Opt["people"]] == ["11", "13"]  # not herself, and only people below her
    P = client.post("/api/staff/infractions/preview", json={"staff": "11", "action": "Warning", "reason": "Llegó tarde", "expiration": "7d"}, headers=O).json()
    assert P["action"] == "Warning" and P["staff"]["name"] == "Ana" and P["expires"] and not P["approval"]
    assert db.db["infractions"].count_documents({}) == 0  # the preview changes nothing
    assert client.post("/api/staff/infractions", json={"staff": "11", "action": "Warning", "reason": "x"}, headers=O).status_code == 400  # no confirm
    R = Issue(client)
    assert R.status_code == 200, R.text
    Doc = db.db["infractions"].find_one({"random_string": R.json()["id"]})
    assert Doc["staff"] == 11 and Doc["management"] == 12 and Doc["Source"] == "web" and Doc["notes"] == "`N/A`"
    assert Events[-1][0] == "infraction" and Events[-1][1] == Doc["_id"]
    Audit = db.db["web_audit"].find_one({})
    assert Audit["user"] == 12 and Audit["action"] == "infraction_issue" and Audit["target"] == 11


def test_issue_escalates_and_goes_to_approval_like_discord():
    Events = []
    client, db = Setup(12, events=Events, extra={"Infraction": {"channel": 777, "Approval": {"channel": 778}},
                                                 "Module Options": {"Infraction Confirmation": True}})
    db.db["infractiontypeactions"].insert_one({"guild_id": G, "name": "Warning", "Escalation": {"Threshold": "2", "Next Type": "Strike"}})
    db.db["infractions"].insert_one({"guild_id": G, "staff": 11, "action": "Warning", "random_string": "W1", "timestamp": datetime.now()})
    P = client.post("/api/staff/infractions/preview", json={"staff": "11", "action": "Warning", "reason": "Otra vez"}, headers=O).json()
    assert P["action"] == "Strike" and P["asked"] == "Warning" and P["approval"] and P["can_skip_escalation"]
    R = Issue(client, reason="Otra vez", expiration="")
    assert R.status_code == 200 and R.json()["action"] == "Strike"
    Doc = db.db["infractions"].find_one({"random_string": R.json()["id"]})
    assert Doc["ApprovalStatus"] is True and Doc["EscalatedFrom"] == "Warning"
    assert db.db["infractions"].find_one({"random_string": "W1"})["Upscaled"] is True
    assert Events[-1][0] == "infraction_approval"


def test_issue_refusals():
    client, db = Setup(11, extra=INF)  # staff, not admin
    assert client.get("/api/staff/infractions/options").status_code == 403
    assert Issue(client, staff="13").status_code == 403
    client, db = Setup(12, extra=INF)
    db.db["infractiontypeactions"].insert_one({"guild_id": G, "name": "Demotion", "DemoteRole": True})
    db.db["infractiontypeactions"].insert_one({"guild_id": G, "name": "Termination", "RequiredRoles": [999]})
    assert Issue(client, staff="12").status_code == 403  # herself
    assert Issue(client, action="Inventada").status_code == 400
    assert Issue(client, action="Demotion").status_code == 400  # needs Discord's rank picker
    assert Issue(client, action="Termination").status_code == 403  # type limited to other roles
    assert Issue(client, expiration="5y").status_code == 400
    assert Issue(client, reason="").status_code == 400
    client, db = Setup(12)  # no infraction channel
    assert Issue(client).status_code == 400
    assert db.db["infractions"].count_documents({}) == 0


def test_rank_rule_on_the_web():
    client, db = Setup(13, advanced={"infraction issue": [STAFF]}, extra=INF)  # Carla may issue, but Bea is above her
    R = Issue(client, staff="12")
    assert R.status_code == 403 and "rango" in R.json()["error"]
    R = Issue(client, staff="11")  # Ana has the same rank
    assert R.status_code == 403


def test_actions_need_a_recent_login():
    client, db = Setup(12, extra=INF)
    db.db["web_sessions"].update_many({}, {"$set": {"created_at": datetime.now() - timedelta(hours=73)}})
    R = Issue(client)
    assert R.status_code == 403 and R.json().get("relogin") is True
    assert db.db["infractions"].count_documents({}) == 0
    db.db["web_sessions"].update_many({}, {"$set": {"created_at": datetime.now() - timedelta(hours=71)}})
    assert Issue(client).status_code == 200


def test_actions_are_paced():
    client, db = Setup(12, extra=INF)
    assert Issue(client).status_code == 200
    R = Issue(client)
    assert R.status_code == 429
    assert db.db["infractions"].count_documents({}) == 1


def test_void_like_discord():
    Events = []
    client, db = Setup(12, events=Events, extra=INF)
    Seed(db)
    assert client.post("/api/staff/infractions/void", json={"id": "A1"}, headers=O).status_code == 400  # no confirm
    R = client.post("/api/staff/infractions/void", json={"id": "A1", "confirm": True}, headers=O)
    assert R.status_code == 200, R.text
    Doc = db.db["infractions"].find_one({"random_string": "A1"})
    assert Doc["voided"] is True and "expiration" not in Doc
    assert [E[0] for E in Events[-2:]] == ["infraction_void", "infraction_log"] and Events[-1][2] == "delete"
    client.app_state.actions.clear()
    R = client.post("/api/staff/infractions/void", json={"id": "A1", "confirm": True}, headers=O)
    assert R.status_code == 409  # already voided: the web never deletes for good
    assert db.db["infractions"].find_one({"random_string": "A1"})
    assert client.post("/api/staff/infractions/void", json={"id": "ZZ", "confirm": True}, headers=O).status_code == 404


def test_cannot_void_your_own():
    client, db = Setup(12, extra=INF)
    db.db["infractions"].insert_one({"guild_id": G, "staff": 12, "management": 11, "action": "Warning", "random_string": "M1", "timestamp": datetime.now()})
    R = client.post("/api/staff/infractions/void", json={"id": "M1", "confirm": True}, headers=O)
    assert R.status_code == 403
    assert not db.db["infractions"].find_one({"random_string": "M1"}).get("voided")


# ---------- phase 3: promotions ----------

PROMO = {"Promo": {"channel": 888, "System": {"type": "single", "single": {"Hierarchy": [MOD, SENIOR]}}}}


def Promote(client, **kw):
    return client.post("/api/staff/promotions", json={"staff": "11", "reason": "Gran mes", **kw, "confirm": True}, headers=O)


def test_promote_like_discord():
    Events = []
    client, db = Setup(12, events=Events, extra=PROMO)
    Opt = client.get("/api/staff/promotions/options").json()
    assert Opt["system"] == "single" and [R["name"] for R in Opt["ladders"][0]["ranks"]] == ["Moderador", "Moderador Senior"]
    assert "12" not in [P["id"] for P in Opt["people"]]
    P = client.post("/api/staff/promotions/preview", json={"staff": "11", "reason": "Gran mes"}, headers=O).json()
    assert P["previous"]["name"] == "Moderador" and P["new"]["name"] == "Moderador Senior"
    assert db.db["promotions"].count_documents({}) == 0
    R = Promote(client)
    assert R.status_code == 200, R.text
    Doc = db.db["promotions"].find_one({"random_string": R.json()["id"]})
    assert Doc["new"] == SENIOR and Doc["previous"] == MOD and Doc["Source"] == "web" and Doc["single"] == {"SkipTo": None}
    assert Events[-1][0] == "promotion" and Events[-1][1] == Doc["_id"]
    assert db.db["web_audit"].find_one({"action": "promote"})["target"] == 11


def test_promote_refusals():
    client, db = Setup(11, extra=PROMO)  # not admin
    assert client.get("/api/staff/promotions/options").status_code == 403
    client, db = Setup(12, extra=PROMO)
    assert Promote(client, staff="12").status_code == 403  # herself
    assert Promote(client, reason="").status_code == 400
    assert Promote(client, rank=str(ADMIN)).status_code == 400  # not on the ladder
    client.app_state.guild().get_member(11).roles.append(ROLES[SENIOR])
    R = Promote(client)
    assert R.status_code == 409 and "alto" in R.json()["error"]  # already at the top
    client, db2 = Setup(12, extra={"Promo": {**PROMO["Promo"], "Cooldown": 7}})
    db2.db["Cooldown"].insert_one({"User": 13, "Guild": G, "LastPromoted": datetime.now()})
    assert Promote(client, staff="13").status_code == 409
    assert db2.db["promotions"].count_documents({}) == 0


def test_cannot_promote_to_your_level():
    # Carla (Moderador) may use /promote, but the next rank is above her own
    client, db = Setup(13, advanced={"promote": [STAFF]}, extra=PROMO)
    R = Promote(client)  # Ana: Moderador -> Moderador Senior, which is above Carla's top role
    assert R.status_code == 403
