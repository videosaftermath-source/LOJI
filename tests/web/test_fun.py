"""Entretenimiento (core/web/fun.py): /evento from the website, for the events team and admins only."""

import asyncio
import base64
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

import pytest

from core.events import EVENTS
from core.web.fun import GROWTH_ROLE, TEMPLATE, FunError, ParseStart, WebFun
from tests.web.test_app import G, Login, Member, Role, Setup

TEAM, CHAMP, VOICE = 500, 600000000000000600, 700
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 40


def Run(coro):
    return asyncio.run(coro)


class VoiceChannel(NS):
    pass


class Guild:
    id = G

    def __init__(self, members):
        self.members = {m.id: m for m in members}
        self.roles = [Role(TEAM, "Eventos"), Role(CHAMP, "Campeón", 0xFFD700), NS(id=G, name="@everyone", colour=NS(value=0), position=0, managed=False)]
        for I, R in enumerate(self.roles):
            R.position, R.managed = getattr(R, "position", 10 - I), False
        self.voice_channels = [VoiceChannel(id=VOICE, name="Escenario")]
        self.stage_channels = []

    def get_member(self, id):
        return self.members.get(id)

    def get_role(self, id):
        return next((R for R in self.roles if R.id == id), None)

    def get_channel(self, id):
        return next((C for C in self.voice_channels if C.id == id), None) or (NS(id=1, name="eventos") if id == 900 else None)


class Bot:
    def __init__(self, db):
        self.db, self.calls = db, []

    async def publish(self, guild, event):
        self.calls.append(("publish", event["_id"]))
        await self.db[EVENTS].update_one({"_id": event["_id"]}, {"$set": {"status": "open", "message": {"channel": 900, "id": 42}}})
        return "✅ Evento publicado en #eventos."

    async def preview(self, guild, event, member):
        self.calls.append(("preview", member.id))
        return ""

    async def components(self, guild, event):
        return [{"type": 17, "components": [{"type": 10, "content": f"## {event['title']}"}]}]

    async def finish(self, guild, event, winners, member, settings):
        self.calls.append(("finish", winners))
        return [f"🥇 <@{winners[0]}> · 🪙 5.000"] if winners else [], []

    async def cancel(self, guild, event, member, settings):
        self.calls.append(("cancel", event["_id"]))


def Client(uid=20):
    members = [Member(10), Member(20, [TEAM, GROWTH_ROLE]), Member(21, [TEAM, GROWTH_ROLE]), Member(30, [GROWTH_ROLE], admin=True),
               Member(31, admin=True), Member(40, [GROWTH_ROLE]), Member(41, [TEAM])]
    for M in members:
        M.guild_permissions.manage_guild = False
    client, db, app = Setup(uid, members)
    guild = Guild(members)
    settings = {"organizer_role": TEAM, "channel": 900, "ping_role": None, "color": "#BBA896", "remind_minutes": 60}

    async def S():
        return settings

    async def Offset():
        return 0

    bot = Bot(db)
    app.state.backend.fun = WebFun(db, lambda: guild, S, Offset, bot)
    Login(client)
    return client, db, bot


def Draft(**over):
    when = (datetime.now(timezone.utc) + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    return {"title": "Torneo", "description": "Ven a jugar", "start": when, "prizes": "1: 5000 monedas, @Campeón\n2: Nitro", **over}


def test_only_growth_sees_the_tab_and_discord_decides_the_rest():
    # (user, sees the tab, may run events): growth + events team, growth + admin, growth only,
    # admin without growth, events team without growth, nobody
    for uid, tab, events in ((20, True, True), (30, True, True), (40, True, False), (31, False, False), (41, False, False), (10, False, False)):
        client, _, _ = Client(uid)
        assert client.get("/api/me").json()["access"]["fun"] is tab
        R = client.get("/api/fun")
        assert R.status_code == (200 if tab else 403)
        if tab:
            assert R.json()["access"]["events"] is events and ("open" in R.json()) is events
        assert client.post("/api/fun/events", json=Draft()).status_code == (200 if events else 403)


def test_a_draft_is_saved_with_the_same_rules_as_discord():
    client, db, _ = Client()
    R = client.post("/api/fun/events", json=Draft(slots="20", voice=str(VOICE)))
    assert R.status_code == 200, R.text
    E = R.json()
    assert E["status"] == "draft" and E["slots"] == 20 and E["signup"] and E["native"] and E["voice"] == str(VOICE)
    Doc = Run(db[EVENTS].find_one({"_id": E["id"]}))
    assert Doc["prizes"][0]["coins"] == 5000 and Doc["prizes"][0]["roles"] == [CHAMP] and Doc["prizes"][1]["manual"] == ["Nitro"]
    assert E["prizes_text"] == "1: 5000 monedas, @Campeón\n2: Nitro"  # mentions come back as names
    Over = client.get("/api/fun").json()
    assert [D["id"] for D in Over["drafts"]] == [E["id"]] and Over["template"] == TEMPLATE
    assert Over["settings"]["channel"] == "#eventos" and Over["voice"][0]["name"] == "Escenario"
    assert "@everyone" not in [R_["name"] for R_ in Over["roles"]]
    # changing it keeps the same event
    E2 = client.post("/api/fun/events", json=Draft(id=E["id"], title="Torneo final", slots="")).json()
    assert E2["id"] == E["id"] and E2["title"] == "Torneo final" and E2["slots"] is None


@pytest.mark.parametrize("bad,why", [
    ({"title": ""}, "título"), ({"start": "2000-01-01T10:00"}, "futura"), ({"start": "mañana"}, "futura"),
    ({"prizes": "primero: algo"}, "puesto"), ({"slots": "0x"}, "plazas"), ({"voice": "123"}, "canal"),
    ({"json": "{nope"}, "JSON"), ({"banner": "data:image/png;base64," + base64.b64encode(b"hola").decode()}, "imagen"),
])
def test_bad_drafts_say_why(bad, why):
    client, _, _ = Client()
    R = client.post("/api/fun/events", json=Draft(**bad))
    assert R.status_code == 400 and why in R.json()["error"]


def test_the_banner_is_stored_shown_and_removed():
    client, db, _ = Client()
    E = client.post("/api/fun/events", json=Draft(banner="data:image/png;base64," + base64.b64encode(PNG).decode())).json()
    assert E["banner"]
    R = client.get(f"/api/fun/events/{E['id']}/banner")
    assert R.status_code == 200 and R.headers["content-type"] == "image/png" and R.content == PNG
    client.post("/api/fun/events", json=Draft(id=E["id"], banner_remove=True))
    assert client.get(f"/api/fun/events/{E['id']}/banner").status_code == 404


def test_a_draft_is_only_yours():
    client, db, _ = Client(20)
    E = client.post("/api/fun/events", json=Draft()).json()
    other, _, _ = Client(21)
    other.app.state.backend.fun.db = db
    assert other.post("/api/fun/events", json=Draft(id=E["id"])).status_code == 404
    assert other.post(f"/api/fun/events/{E['id']}/publish").status_code == 404


def test_preview_render_publish_and_discard():
    client, db, bot = Client()
    E = client.post("/api/fun/events", json=Draft()).json()
    assert client.get(f"/api/fun/events/{E['id']}/render").json()["components"][0]["components"][0]["content"] == "## Torneo"
    assert client.post(f"/api/fun/events/{E['id']}/preview").json()["ok"] and ("preview", 20) in bot.calls
    R = client.post(f"/api/fun/events/{E['id']}/publish").json()
    assert R["ok"] and R["event"]["status"] == "open" and R["event"]["link"].endswith("/900/42")
    assert client.post(f"/api/fun/events/{E['id']}/publish").status_code == 404  # not a draft anymore
    E2 = client.post("/api/fun/events", json=Draft()).json()
    assert client.post(f"/api/fun/events/{E2['id']}/discard").json()["ok"]
    assert Run(db[EVENTS].find_one({"_id": E2["id"]})) is None


def test_finish_and_cancel_only_open_events_once():
    client, db, bot = Client()
    E = client.post("/api/fun/events", json=Draft()).json()
    client.post(f"/api/fun/events/{E['id']}/publish")
    Winner = "1" * 18
    R = client.post(f"/api/fun/events/{E['id']}/finish", json={"winners": [Winner, Winner, "nope"]}).json()
    assert R["ok"] and ("finish", [int(Winner)]) in bot.calls and R["results"] == ["🥇 @alguien · 🪙 5.000"]
    assert Run(db[EVENTS].find_one({"_id": E["id"]}))["status"] == "finished"
    assert client.post(f"/api/fun/events/{E['id']}/finish", json={}).status_code == 409
    assert client.post(f"/api/fun/events/{E['id']}/cancel").status_code == 409
    E2 = client.post("/api/fun/events", json=Draft()).json()
    client.post(f"/api/fun/events/{E2['id']}/publish")
    assert client.post(f"/api/fun/events/{E2['id']}/cancel").json()["ok"]
    History = client.get("/api/fun").json()["history"]
    assert {H["status"] for H in History} == {"finished", "cancelled"}


def test_dates_from_the_picker_are_server_time():
    now = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)
    assert ParseStart("2026-12-20T18:00", now, -5) == datetime(2026, 12, 20, 23, 0, tzinfo=timezone.utc)
    assert ParseStart("2d", now, 0) == now + timedelta(days=2)
    with pytest.raises(FunError):
        ParseStart("2026-12-17T18:00", now, 0)
