"""El Arbolito (core/xmas.py, core/web/xmas.py): trees, gifts with coins, a message and a song, opened on the 25th."""

from datetime import datetime, timezone
from types import SimpleNamespace as NS

import pytest

from core import xmas as X
from core.economy.service import EconomyService
from core.web.xmas import WebXmas
from tests.web.test_app import G, Login, Member, Setup

DEC_18 = datetime(2026, 12, 18, 15, tzinfo=timezone.utc)
XMAS = datetime(2026, 12, 25, 15, tzinfo=timezone.utc)


async def Titled(song):
    return "Villancico"


def Client(now=DEC_18, balance=2000):
    client, db, app = Setup(members=[Member(10), Member(11), Member(12)])
    Eco = EconomyService(db)
    if balance:
        import asyncio

        asyncio.run(Eco.Add(G, 10, balance, "test"))
    Clock = NS(now=now)
    Sent = []

    async def dm(member, text):
        Sent.append((member.id, text))

    async def offset():
        return -5

    Guild = app.state.guild
    Guild.members[11].roles = [NS(id=50, name="Moderación", colour=NS(value=0xFF0000), hoist=True, position=5)]
    Guild.members[11].display_name = "Luna"
    app.state.backend.xmas = WebXmas(db, lambda: Guild, Eco, offset, dm=dm, now=lambda: Clock.now, title=Titled, url="https://loji.test")
    Login(client)
    return client, Eco, Clock, Sent


TREE = {"color": "verde", "topper": "dorada", "lights": "calidas", "balls": "nordicas"}
GIFT = {"to": "11", "shape": "cubo", "wrap": "lunares", "color": "rojo", "message": "¡Feliz Navidad, Luna!", "coins": 300,
        "song": "https://youtu.be/dQw4w9WgXcQ"}


# ---------------- the season ----------------

@pytest.mark.parametrize("when,phase", [
    (datetime(2026, 11, 30, 12, tzinfo=timezone.utc), "soon"),
    (DEC_18, "gifting"),
    (datetime(2026, 12, 25, 4, tzinfo=timezone.utc), "gifting"),  # still the 24th in UTC-5
    (XMAS, "christmas"),
    (datetime(2026, 12, 28, tzinfo=timezone.utc), "opening"),
    (datetime(2027, 1, 6, 20, tzinfo=timezone.utc), "opening"),
    (datetime(2027, 1, 7, 6, tzinfo=timezone.utc), "closed"),
])
def test_the_season_follows_the_servers_clock(when, phase):
    S = X.Season(when, -5)
    assert S["phase"] == phase and S["year"] == 2026
    assert S["can_give"] == (phase in ("gifting", "christmas")) and S["can_open"] == (phase in ("christmas", "opening"))


def test_messages_are_short_and_without_links():
    assert X.CleanMessage("  hola   \n\n\n\n mundo ") == "hola\n\nmundo"
    assert "@\u200beveryone" in X.CleanMessage("hola @everyone")
    for Bad in ("x" * 281, "mira https://x.com", "discord.gg/abc"):
        with pytest.raises(X.XmasError):
            X.CleanMessage(Bad)
    for Bad in (-1, 501, "mucho"):
        with pytest.raises(X.XmasError):
            X.CheckCoins(Bad)
    assert X.CheckCoins("500") == 500 and X.CheckCoins(None) == 0


# ---------------- trees ----------------

def test_the_tab_shows_in_december():
    client, *_ = Client()
    assert client.get("/api/me").json()["access"]["xmas"] is True
    client, Eco, Clock, _ = Client(now=datetime(2027, 2, 1, tzinfo=timezone.utc))
    assert client.get("/api/me").json()["access"]["xmas"] is False
    assert client.get("/api/arbolito").status_code == 404


def test_decorating_your_tree():
    client, *_ = Client()
    R = client.get("/api/arbolito").json()
    assert R["tree"] is None and R["season"]["phase"] == "gifting" and len(R["options"]["colors"]) == 10
    assert client.post("/api/arbolito/arbol", json={**TREE, "topper": "cometa"}).status_code == 400
    assert client.post("/api/arbolito/arbol", json=TREE).json()["tree"] == TREE
    client.post("/api/arbolito/arbol", json={**TREE, "color": "blanco", "lights": "colores"})
    R = client.get("/api/arbolito").json()
    assert R["tree"]["color"] == "blanco" and R["stats"]["trees"] == 1


def test_members_are_grouped_by_their_shown_role():
    client, *_ = Client()
    Groups = client.get("/api/arbolito/miembros").json()["groups"]
    assert [G_["name"] for G_ in Groups] == ["Moderación", "Miembros"]
    assert Groups[0]["members"][0]["name"] == "Luna" and Groups[0]["color"] == "#ff0000"
    assert [M["id"] for G_ in client.get("/api/arbolito/miembros?q=lun").json()["groups"] for M in G_["members"]] == ["11"]


# ---------------- gifts ----------------

def test_leaving_a_gift_takes_the_coins_without_tax():
    client, Eco, Clock, Sent = Client()
    R = client.post("/api/arbolito/regalo", json=GIFT)
    assert R.status_code == 200, R.text
    assert R.json()["balance"] == 1700  # 300 exactly, no tax
    assert Sent and Sent[0][0] == 11 and "regalo" in Sent[0][1] and "loji.test/arbolito" in Sent[0][1]
    # one per tree
    assert client.post("/api/arbolito/regalo", json=GIFT).status_code == 409
    Tree = client.get("/api/arbolito/arbol/11").json()
    assert Tree["user"]["name"] == "Luna" and Tree["given"] and len(Tree["gifts"]) == 1
    assert "inside" not in Tree["gifts"][0] and "message" not in Tree["gifts"][0]  # closed for everyone
    Sent_ = client.get("/api/arbolito").json()["sent"][0]
    assert Sent_["coins"] == 300 and Sent_["song"]["title"] == "Villancico" and not Sent_["opened"]


@pytest.mark.parametrize("change,why", [
    ({"to": "10"}, "demás"), ({"to": "999"}, "quién"), ({"coins": 501}, "500"), ({"wrap": "papel"}, "papel"),
    ({"message": "", "song": "", "coins": 0}, "Pon algo"), ({"song": "https://example.com/x"}, "canciones"),
    ({"coins": 400}, "No te alcanza"),
])
def test_bad_gifts_are_refused(change, why):
    client, *_ = Client(balance=100)
    R = client.post("/api/arbolito/regalo", json={**GIFT, **change})
    assert R.status_code == 400 and why in R.json()["error"]


def test_anonymous_gifts_hide_who_left_them():
    client, *_ = Client()
    client.post("/api/arbolito/regalo", json={**GIFT, "anonymous": True})
    Box = client.get("/api/arbolito/arbol/11").json()["gifts"][0]
    assert Box["from"] is None and Box["mine"] and Box["anonymous"]


def test_taking_a_gift_back_returns_the_coins():
    client, *_ = Client()
    Id = client.post("/api/arbolito/regalo", json=GIFT).json()["gift"]["id"]
    R = client.post(f"/api/arbolito/regalo/{Id}/retirar")
    assert R.status_code == 200 and R.json()["balance"] == 2000
    assert client.post("/api/arbolito/regalo", json=GIFT).status_code == 200  # and a new one can be left


def test_gifts_open_on_christmas_and_pay_the_coins():
    client, Eco, Clock, Sent = Client()
    Id = client.post("/api/arbolito/regalo", json=GIFT).json()["gift"]["id"]
    # Luna opens it: log in as 11
    other, _db, app = None, None, None
    import asyncio

    X_ = client.app.state.backend.xmas
    Luna = client.app.state.guild.members[11]
    with pytest.raises(X.XmasError, match="Todavía no"):
        asyncio.run(X_.Open(Luna, Id))
    with pytest.raises(X.XmasError, match="no es para ti"):
        asyncio.run(X_.Open(client.app.state.guild.members[12], Id))
    Clock.now = XMAS
    R = asyncio.run(X_.Open(Luna, Id))
    assert R["inside"]["message"] == "¡Feliz Navidad, Luna!" and R["inside"]["coins"] == 300 and R["balance"] == 300
    assert R["inside"]["song"]["platform"] == "youtube"
    with pytest.raises(X.XmasError, match="ya está abierto"):
        asyncio.run(X_.Open(Luna, Id))
    # an opened gift can't be taken back
    assert client.post(f"/api/arbolito/regalo/{Id}/retirar").status_code == 409
    Mine = asyncio.run(X_.Overview(Luna))["gifts"][0]
    assert Mine["opened"] and Mine["inside"]["coins"] == 300


def test_christmas_morning_dm_goes_once():
    client, Eco, Clock, Sent = Client()
    client.post("/api/arbolito/regalo", json=GIFT)
    import asyncio

    X_ = client.app.state.backend.xmas
    Sent.clear()
    assert asyncio.run(X_.Morning()) == 0  # not Christmas yet
    Clock.now = XMAS  # 10:00 in UTC-5
    assert asyncio.run(X_.Morning()) == 1 and "1 regalo" in Sent[-1][1]
    assert asyncio.run(X_.Morning()) == 0


def test_dms_about_new_gifts_are_spaced_out():
    client, Eco, Clock, Sent = Client(balance=5000)
    import asyncio

    X_ = client.app.state.backend.xmas
    Me12 = client.app.state.guild.members[12]
    client.post("/api/arbolito/regalo", json=GIFT)
    asyncio.run(Eco.Add(G, 12, 100, "t"))
    asyncio.run(X_.Give(Me12, {**GIFT, "coins": 0}))
    assert len(Sent) == 1  # Luna was told once
