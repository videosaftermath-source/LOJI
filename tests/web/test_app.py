import asyncio
import os
from types import SimpleNamespace as NS

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")

import pytest
from fastapi.testclient import TestClient

from core import levels as L
from core.economy.constants import USERS
from core.web.app import COOKIE, SECRET_HEADER, STATE, Backend, CreateApp
from core.web.sessions import Hash, Sessions
from core.web.settings import WebSettings
from tests.economy.fakes import DB

G = 1
SECRET = "s" * 40
STAFF_ROLE, ADMIN_ROLE, LEVEL_ROLE = 100, 200, 300


def Role(id, name="r", color=0):
    return NS(id=id, name=name, colour=NS(value=color))


class Avatar:
    def replace(self, **k):
        return NS(url="https://cdn/avatar.png")


def Member(id, roles=(), admin=False):
    return NS(id=id, display_name=f"user{id}", display_avatar=Avatar(), roles=[Role(r) for r in roles],
              guild_permissions=NS(administrator=admin), guild=NS(id=G))


class Guild:
    id = G

    def __init__(self, members):
        self.members = {m.id: m for m in members}

    def get_member(self, id):
        return self.members.get(id)

    def get_role(self, id):
        return Role(id, "Nivel 1", 0xFF0000) if id == LEVEL_ROLE else None


class OAuth:
    def __init__(self, user_id):
        self.user_id = user_id

    def AuthorizeUrl(self, state):
        return f"https://discord.com/oauth2/authorize?state={state}"

    async def Identify(self, code):
        assert code == "good"
        return {"id": str(self.user_id), "username": "x"}


def Setup(user_id=10, members=None, economy_on=True):
    db = DB()
    members = members if members is not None else [Member(10), Member(11, [STAFF_ROLE]), Member(12, [ADMIN_ROLE])]
    guild = Guild(members)
    for m in members:
        m.guild = guild
    config = {"Permissions": {"staffrole": [STAFF_ROLE], "adminrole": [ADMIN_ROLE]}, "Modules": {"Economy": economy_on}}
    levels = {**L.SETTINGS, "roles": [{"role": LEVEL_ROLE, "xp": 100}, {"role": 999, "xp": 5000}]}

    async def member(uid):
        return guild.get_member(uid)

    async def cfg():
        return config

    async def lv():
        return levels

    async def badges(m):
        return [{"name": "Booster", "color": (244, 127, 255)}]

    async def banner(m):
        return b"\xff\xd8jpeg-of-" + str(m.id).encode()

    from core.economy.config import Merge
    from core.economy.constants import DEFAULT_CONFIG
    from core.economy.registry import Build
    from core.economy.service import EconomyService
    from core.web.casino import WebCasino

    eco = Build(EconomyService(db))
    eco_config = Merge(DEFAULT_CONFIG, {})

    async def ecfg():
        return eco_config

    played = []
    casino = WebCasino(db, eco, ecfg, played.append)
    from core.web.gacha import WebGacha

    pulled = []
    gacha = WebGacha(db, eco, ecfg, lambda uid, n: pulled.append((uid, n)))
    settings = WebSettings(SECRET, "cid", "csecret", "https://loji.test", G)
    backend = Backend(lambda: guild, member, cfg, lv, badges, banner, casino, gacha)
    app = CreateApp(settings, db, backend, OAuth(user_id))
    app.state.backend = backend
    app.state.played = played
    app.state.pulled = pulled
    app.state.eco = eco
    client = TestClient(app, base_url="https://loji.test", headers={SECRET_HEADER: SECRET})
    app.state.guild = guild
    return client, db, app


def Login(client):
    R = client.get("/api/auth/login", follow_redirects=False)
    assert R.status_code == 302
    State = client.cookies.get(STATE)
    assert State and f"state={State}" in R.headers["location"]
    R = client.get(f"/api/auth/callback?code=good&state={State}", follow_redirects=False)
    assert R.status_code == 302 and R.headers["location"] == "/"
    assert client.cookies.get(COOKIE)
    return R


def test_requests_without_the_worker_secret_are_refused():
    client, _, _ = Setup()
    assert client.get("/api/health", headers={SECRET_HEADER: "nope"}).status_code == 403
    assert client.get("/api/health").status_code == 200


def test_me_needs_login():
    client, _, _ = Setup()
    assert client.get("/api/me").status_code == 401


def test_login_and_profile():
    client, db, _ = Setup(user_id=10)
    db.db[USERS].insert_many([{"guild_id": G, "user_id": 10, "balance": 500}, {"guild_id": G, "user_id": 11, "balance": 900}])
    db.db[L.LEVELS].insert_many([{"_id": f"{G}:10", "guild_id": G, "user_id": 10, "xp": 150}])
    Login(client)
    Me = client.get("/api/me").json()
    assert Me["id"] == "10"
    assert Me["coins"]["balance"] == 500 and Me["coins"]["rank"] == 2
    assert Me["coins"]["currency"]["name"] == "Créditos"
    assert Me["points"]["total"] == 150 and Me["points"]["rank"] == 1
    assert Me["points"]["role"]["name"] == "Nivel 1" and Me["points"]["role"]["color"] == "#ff0000"
    assert Me["points"]["next"] is None  # role 999 doesn't exist in the guild
    assert Me["access"] == {"staff": False, "admin": False, "fun": False, "xmas": False}


def test_session_token_is_stored_hashed():
    client, db, _ = Setup()
    Login(client)
    Token = client.cookies.get(COOKIE)
    Docs = list(db.db["web_sessions"].find())
    assert len(Docs) == 1 and Docs[0]["_id"] == Hash(Token) and Token not in str(Docs[0])


@pytest.mark.parametrize("uid,staff,admin", [(11, True, False), (12, True, True)])
def test_staff_and_admin_use_the_bot_roles(uid, staff, admin):
    client, _, _ = Setup(user_id=uid)
    Login(client)
    assert client.get("/api/me").json()["access"] == {"staff": staff, "admin": admin, "fun": False, "xmas": False}


def test_wrong_state_is_rejected():
    client, _, _ = Setup()
    client.get("/api/auth/login", follow_redirects=False)
    R = client.get("/api/auth/callback?code=good&state=forged", follow_redirects=False)
    assert R.headers["location"] == "/?error=login"
    assert not client.cookies.get(COOKIE)


def test_people_outside_the_server_cannot_log_in():
    client, _, _ = Setup(user_id=77)
    client.get("/api/auth/login", follow_redirects=False)
    R = client.get(f"/api/auth/callback?code=good&state={client.cookies.get(STATE)}", follow_redirects=False)
    assert R.headers["location"] == "/?error=not_member"


def test_leaving_the_server_ends_access():
    client, _, app = Setup(user_id=10)
    Login(client)
    assert client.get("/api/me").status_code == 200
    del app.state.guild.members[10]
    assert client.get("/api/me").status_code == 403


def test_logout():
    client, _, _ = Setup()
    Login(client)
    Token = client.cookies.get(COOKIE)
    assert client.post("/api/auth/logout").status_code == 200
    client.cookies.set(COOKIE, Token)
    assert client.get("/api/me").status_code == 401


def test_leaderboard():
    client, db, _ = Setup()
    db.db[USERS].insert_many([{"guild_id": G, "user_id": i, "balance": i * 10} for i in range(10, 30)])
    Login(client)
    R = client.get("/api/leaderboard?kind=coins").json()
    assert R["pages"] == 2 and R["rows"][0]["id"] == "29" and R["rows"][0]["value"] == 290
    assert R["rows"][0]["name"] == "Usuario que se fue"
    assert client.get("/api/leaderboard?kind=nope").status_code == 400


def test_expired_sessions_do_not_count():
    db = DB()
    S = Sessions(db, days=7)
    Token = asyncio.run(S.Create(1, "x"))
    from datetime import datetime, timedelta, timezone
    db.db["web_sessions"].update_one({}, {"$set": {"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)}})
    assert asyncio.run(S.Get(Token)) is None


def test_profile_has_server_card_data():
    client, db, _ = Setup(user_id=10)
    db.db["profile_cards"].insert_one({"_id": f"{G}:10", "bio": "hola", "karma": 7, "banner": "04_sakura_mankai"})
    Login(client)
    Me = client.get("/api/me").json()
    assert Me["bio"] == "hola" and Me["karma"] == 7
    assert Me["badges"] == [{"name": "Booster", "color": "#f47fff"}]
    assert Me["banner"].startswith("/api/members/10/banner?v=")
    R = client.get(Me["banner"])
    assert R.status_code == 200 and R.headers["content-type"] == "image/jpeg" and R.content.endswith(b"10")


def test_banner_version_changes_with_the_choice():
    from core.web.profile import BannerVersion

    assert BannerVersion({"banner": "a"}) != BannerVersion({"banner": "b"})
    assert BannerVersion({"banner": "custom", "custom": b"1"}) != BannerVersion({"banner": "custom", "custom": b"2"})


def test_other_members_profiles():
    client, _, _ = Setup(user_id=10)
    Login(client)
    R = client.get("/api/members/11")
    assert R.status_code == 200 and R.json()["id"] == "11" and "access" not in R.json()
    assert client.get("/api/members/999").status_code == 404
    assert client.get("/api/members/abc").status_code == 404


def test_login_button_gets_discords_address():
    client, _, _ = Setup()
    R = client.post("/api/auth/start", json={})
    State = client.cookies.get(STATE)
    assert R.status_code == 200 and State and f"state={State}" in R.json()["url"]
    R = client.get(f"/api/auth/callback?code=good&state={State}", follow_redirects=False)
    assert R.status_code == 302 and R.headers["location"] == "/" and client.cookies.get(COOKIE)


def test_the_login_page_hands_the_code_over():
    client, _, _ = Setup()
    assert WebSettings(SECRET, "cid", "csecret", "https://loji.test", G).redirect_uri == "https://loji.test/entrar"
    client.post("/api/auth/start", json={})
    State = client.cookies.get(STATE)
    assert client.post("/api/auth/finish", json={"code": "good", "state": "otro"}).json() == {"error": "login"}
    R = client.post("/api/auth/finish", json={"code": "good", "state": State})
    assert R.status_code == 200 and client.cookies.get(COOKIE)
    assert client.get("/api/me").status_code == 200


def test_coming_back_in_another_browser_still_logs_in():
    # on a phone the Discord app may open the way back outside the browser that started: no state cookie there
    client, _, _ = Setup()
    client.post("/api/auth/start", json={})
    State = client.cookies.get(STATE)
    other, _, _ = Setup()
    R = other.post("/api/auth/finish", json={"code": "good", "state": State})
    assert R.status_code == 200 and other.cookies.get(COOKIE)
    # a state we didn't sign, or one changed by hand, is still refused
    Ts, Nonce, Sig = State.split(".")
    for Bad in (f"{Ts}.{Nonce}.{'0' * 32}", f"{Ts}.otro.{Sig}", "forged"):
        third, _, _ = Setup()
        assert third.post("/api/auth/finish", json={"code": "good", "state": Bad}).json() == {"error": "login"}


def test_an_old_login_state_expires(monkeypatch):
    import time as T

    client, _, _ = Setup()
    client.post("/api/auth/start", json={})
    State = client.cookies.get(STATE)
    other, _, _ = Setup()
    Now = T.time()
    monkeypatch.setattr(T, "time", lambda: Now + 3600)
    assert other.post("/api/auth/finish", json={"code": "good", "state": State}).json() == {"error": "login"}


def test_xiao_yues_guides_are_remembered():
    client, _, _ = Setup(user_id=10)
    Login(client)
    assert client.get("/api/me").json()["tutorials"] == []
    assert client.post("/api/me/tutorial", json={"name": "web"}).json() == {"ok": True}
    assert client.post("/api/me/tutorial", json={"name": "web"}).status_code == 200  # twice is fine
    assert client.post("/api/me/tutorial", json={"name": "ciudad"}).status_code == 200
    assert client.get("/api/me").json()["tutorials"] == ["ciudad", "web"]
    assert client.post("/api/me/tutorial", json={"name": "otra"}).status_code == 400
    other, _, _ = Setup(user_id=11)
    assert other.post("/api/me/tutorial", json={"name": "web"}).status_code == 401
