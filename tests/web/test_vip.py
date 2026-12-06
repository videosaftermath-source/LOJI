import os

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")

from datetime import datetime
from types import SimpleNamespace as NS

from fastapi.testclient import TestClient

from core import levels as L
from core.web.app import SECRET_HEADER, Backend, CreateApp
from core.web.settings import WebSettings
from core.web.vip import Lines, Sections, WebVip
from core import vip as V
from tests.economy.fakes import DB
from tests.web.test_app import SECRET, Login, OAuth
from tests.web.test_staff import Guild, Member

G = 1
ICONO, LEYENDA = 301, 303


def Setup(user_id=11, booster=False, community=None):
    db = DB()
    members = [Member(11, name="Ana"), Member(12, name="Bea")]
    members[0].roles = [NS(id=LEYENDA, position=4)] if user_id == 11 else []
    members[0].premium_since = datetime.now() if booster else None
    members[1].premium_since = None
    guild = Guild(members)
    for M in members:
        M.guild = guild
    db.db["community_config"].insert_one({"_id": G, "vip": {"role_icono": ICONO, "role_leyenda": LEYENDA, "price_icono": "$4.99 al mes"},
                                          "colors": {"roles": [1, 2, 3]}, **(community or {})})

    async def member(uid):
        return guild.get_member(uid)

    async def cfg():
        return {}

    async def lv():
        return L.SETTINGS

    async def eco():
        return {"booster": {"enabled": True, "multiplier": 1.3, "gacha_luck": 0.5, "reward": 500}}

    vip = WebVip(db, lambda: guild, eco)
    app = CreateApp(WebSettings(SECRET, "cid", "csecret", "https://loji.test", G), db,
                    Backend(lambda: guild, member, cfg, lv, vip=vip), OAuth(user_id))
    client = TestClient(app, base_url="https://loji.test", headers={SECRET_HEADER: SECRET})
    Login(client)
    return client, db


def test_tier_texts_become_sections():
    S = Sections(V.TEXTS["estrella"])
    assert S["intro"].startswith("Ya no solo tienes un lugar")
    assert [X["title"] for X in S["sections"]] == ["Estatus y rol", "Economía", "Extras"]
    assert "5.000 monedas cada mes" in S["sections"][1]["items"]
    assert S["note"] == "A medida que el servidor crezca, se desbloquearán más beneficios"
    assert not any(":ESS" in I for X in S["sections"] for I in X["items"])


def test_card_lines():
    Out = Lines("🏆 **Beneficios** · TAG & VANITY\n💎 **Rol destacado** arriba\n😀 Emojis externos")
    assert Out == [{"icon": "💎", "text": "**Rol destacado** arriba"}, {"icon": "😀", "text": "Emojis externos"}]


def test_vip_page():
    client, db = Setup(booster=True)
    D = client.get("/api/vip").json()
    assert [T["name"] for T in D["tiers"]] == ["Ícono", "Estrella", "Leyenda"]
    assert D["tiers"][0]["price"] == "$4.99 al mes" and D["tiers"][1]["price"] == "$7.99 al mes"  # configured, then default
    assert [T["mine"] for T in D["tiers"]] == [False, False, True]
    assert D["tiers"][0]["banner"].startswith("https://cdn.imgchest.com/") and D["kofi"].startswith("https://ko-fi.com/")
    assert D["booster"]["mine"] is True and any("x1.3" in P["text"] for P in D["booster"]["perks"])
    assert any("3 colores" in P["text"] for P in D["booster"]["perks"])
    assert any(P["text"] == "**500** monedas de regalo al boostear, una vez por boost" for P in D["booster"]["perks"])
    assert any("Rol destacado" in P["text"] for P in D["tag"]["perks"]) and D["tag"]["mine"] is False


def test_vip_page_for_someone_without_anything():
    client, db = Setup(12)
    D = client.get("/api/vip").json()
    assert not any(T["mine"] for T in D["tiers"]) and D["booster"]["mine"] is False


def test_vip_needs_login():
    client, db = Setup()
    client.cookies.clear()
    assert client.get("/api/vip").status_code == 401
