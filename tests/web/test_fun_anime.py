"""Entretenimiento → Anime (core/web/fun_anime.py): /anime from the website."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

import pytest

from core.anime import SHOWS
from core.web.fun import GROWTH_ROLE, WebFun
from tests.web.test_app import G, Login, Member, Role, Setup

ANIME_TEAM, PING, AUDITORIO, AVISOS = 500, 501, 700, 900


class Guild:
    id = G
    name = "LOJI"

    def __init__(self, members):
        self.members = list(members)
        self.roles = [Role(ANIME_TEAM, "Anime"), Role(PING, "Otakus"), NS(id=G, name="@everyone", colour=NS(value=0))]
        for I, R in enumerate(self.roles):
            R.position, R.managed = 10 - I, False
        self.text_channels = [NS(id=AVISOS, name="anime")]
        self.voice_channels = [NS(id=AUDITORIO, name="Auditorio")]
        self.stage_channels = []

    def get_member(self, id):
        return next((M for M in self.members if M.id == id), None)

    def get_role(self, id):
        return next((R for R in self.roles if R.id == id), None)

    def get_channel(self, id):
        return next((C for C in self.text_channels + self.voice_channels if C.id == id), None)


class Bot:
    def __init__(self):
        self.calls = []

    async def anime_refresh(self, guild):
        self.calls.append("refresh")

    async def anime_publish(self, guild):
        self.calls.append("publish")
        return "✅ Horario publicado en #anime: se actualizará solo con cada cambio."

    async def anime_image(self, guild):
        return b"\x89PNG fake"


def Client(uid=20, settings=None):
    members = [Member(10), Member(20, [ANIME_TEAM, GROWTH_ROLE]), Member(21, [ANIME_TEAM]), Member(30, [GROWTH_ROLE], admin=True),
               Member(40, [GROWTH_ROLE])]
    for M in members:
        M.guild_permissions.manage_guild = False
        M.name = M.display_name
    client, db, app = Setup(uid, members)
    guild = Guild(members)
    S = settings if settings is not None else {"team_role": ANIME_TEAM, "stage": AUDITORIO, "channel": AVISOS, "ping_role": None,
                                               "staff_channel": None, "remind_minutes": 15, "staff_minutes": 60, "schedule_message": None}

    async def Get():
        return S

    async def Save(changes):
        S.update(changes)

    async def Events():
        return {"organizer_role": None}

    async def Offset():
        return -5

    bot = Bot()
    app.state.backend.fun = WebFun(db, lambda: guild, Events, Offset, bot, anime_settings=Get, anime_save=Save)
    Login(client)
    return client, db, bot, S


SHOW = {"title": "Frieren", "day": 4, "time": "21:00", "streamer": "21", "episode": 3, "total": 28}


def test_who_runs_the_schedule():
    # growth + anime team, growth + admin: yes; growth alone: sees the tab but not the anime
    for uid, anime in ((20, True), (30, True), (40, False)):
        client, *_ = Client(uid)
        assert client.get("/api/me").json()["access"]["fun"] is True
        assert client.get("/api/fun").json()["access"]["anime"] is anime
        R = client.get("/api/fun/anime")
        assert R.status_code == (200 if anime else 403)
    client, *_ = Client(21)  # anime team without the growth role: not even the tab
    assert client.get("/api/fun/anime").status_code == 403


def test_add_change_and_remove_a_show():
    client, db, bot, _ = Client()
    R = client.post("/api/fun/anime", json=SHOW)
    assert R.status_code == 200, R.text
    Show = R.json()["show"]
    assert Show["day_name"] == "Viernes" and Show["time"] == "21:00" and Show["streamer"]["name"] == "user21"
    assert Show["episode_text"] == "Episodio 3 de 28" and bot.calls == ["refresh"]
    O = client.get("/api/fun/anime").json()
    assert [S["title"] for S in O["shows"]] == ["Frieren"] and O["settings"]["channel"]["name"] == "anime"
    assert [P["name"] for P in O["team"]] == ["user20", "user21"]

    R = client.post("/api/fun/anime", json={**SHOW, "id": Show["id"], "title": "Frieren 2", "time": "22.30", "total": 0})
    assert R.status_code == 200 and R.json()["show"]["time"] == "22:30" and R.json()["show"]["total"] is None
    assert client.post(f"/api/fun/anime/{Show['id']}/remove").status_code == 200
    assert client.get("/api/fun/anime").json()["shows"] == []
    assert client.post(f"/api/fun/anime/{Show['id']}/remove").status_code == 404


@pytest.mark.parametrize("bad,word", [({"title": ""}, "título"), ({"day": 7}, "día"), ({"time": "25:00"}, "hora"),
                                      ({"streamer": "999"}, "transmite"), ({"episode": 0}, "episodio"), ({"total": "x"}, "total")])
def test_bad_shows(bad, word):
    client, *_ = Client()
    R = client.post("/api/fun/anime", json={**SHOW, **bad})
    assert R.status_code == 400 and word in R.json()["error"].lower()


def test_marking_how_many_episodes_aired():
    client, db, bot, _ = Client()
    Id = client.post("/api/fun/anime", json=SHOW).json()["show"]["id"]
    Key = (datetime.now(timezone.utc) - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M")
    import asyncio

    asyncio.run(db[SHOWS].update_one({"_id": Id}, {"$set": {f"done.{Key}": ["staff", "viewers", "start"]}}))
    Pending = client.get("/api/fun/anime").json()["pending"]
    assert len(Pending) == 1 and Pending[0]["title"] == "Frieren"
    Mark = Pending[0]["key"]
    R = client.post(f"/api/fun/anime/{Id}/aired", json={"key": Mark, "n": 2})
    assert R.status_code == 200 and "Episodio 5 de 28" in R.json()["message"]
    assert client.post(f"/api/fun/anime/{Id}/aired", json={"key": Mark, "n": 2}).status_code == 409  # once, like the buttons
    assert client.get("/api/fun/anime").json()["pending"] == []
    assert client.get("/api/fun/anime").json()["shows"][0]["episode"] == 5


def test_settings_are_for_admins():
    client, _, _, S = Client(20)
    assert client.post("/api/fun/anime/settings", json={"remind_minutes": 30}).status_code == 403
    client, _, bot, S = Client(30)
    R = client.post("/api/fun/anime/settings", json={"team_role": str(ANIME_TEAM), "ping_role": str(PING), "remind_minutes": 30,
                                                       "staff_channel": ""})
    assert R.status_code == 200 and S["ping_role"] == PING and S["remind_minutes"] == 30 and S["staff_channel"] is None
    assert client.post("/api/fun/anime/settings", json={"remind_minutes": 0}).status_code == 400
    assert client.post("/api/fun/anime/settings", json={"team_role": ""}).status_code == 400
    assert client.post("/api/fun/anime/settings", json={"channel": "12345"}).status_code == 400


def test_publish_and_picture():
    client, _, bot, S = Client()
    assert client.post("/api/fun/anime/publish").json()["message"].startswith("✅") and "publish" in bot.calls
    R = client.get("/api/fun/anime/schedule.png")
    assert R.status_code == 200 and R.headers["content-type"] == "image/png"
    S["channel"] = None
    assert client.post("/api/fun/anime/publish").status_code == 400
    assert client.get("/api/fun/anime/members?q=user2").json()["members"][0]["name"] == "user20"


def Picture(w=300, h=420):
    import base64
    import io

    from PIL import Image

    Out = io.BytesIO()
    Image.new("RGB", (w, h), (200, 40, 90)).save(Out, "PNG")
    return "data:image/png;base64," + base64.b64encode(Out.getvalue()).decode()


def test_cover_upload_change_and_remove():
    from PIL import Image
    import io

    client, db, _, _ = Client()
    R = client.post("/api/fun/anime", json={**SHOW, "cover": Picture()})
    assert R.status_code == 200, R.text
    Show = R.json()["show"]
    assert Show["cover"].startswith(f"/api/fun/anime/{Show['id']}/cover.jpg?v=")
    Got = client.get(f"/api/fun/anime/{Show['id']}/cover.jpg")
    assert Got.status_code == 200 and Got.headers["content-type"] == "image/jpeg"
    assert Image.open(io.BytesIO(Got.content)).size == (360, 504)  # cropped to a 5:7 poster

    # Saving without "cover" keeps it; false takes it away.
    R = client.post("/api/fun/anime", json={**SHOW, "id": Show["id"], "title": "Frieren 2"})
    assert R.json()["show"]["cover"] == Show["cover"]
    R = client.post("/api/fun/anime", json={**SHOW, "id": Show["id"], "cover": False})
    assert R.json()["show"]["cover"] is None
    assert client.get(f"/api/fun/anime/{Show['id']}/cover.jpg").status_code == 404

    Bad = client.post("/api/fun/anime", json={**SHOW, "cover": "data:image/png;base64,bm90IGFuIGltYWdl"})
    assert Bad.status_code == 400 and "imagen" in Bad.json()["error"]
    Bad = client.post("/api/fun/anime", json={**SHOW, "cover": "https://example.com/x.png"})
    assert Bad.status_code == 400


def test_removing_a_show_removes_its_cover():
    client, db, _, _ = Client()
    Show = client.post("/api/fun/anime", json={**SHOW, "cover": Picture()}).json()["show"]
    client.post(f"/api/fun/anime/{Show['id']}/remove")
    assert client.get(f"/api/fun/anime/{Show['id']}/cover.jpg").status_code == 404


def test_cover_is_for_the_team():
    client, _, _, _ = Client()
    Show = client.post("/api/fun/anime", json={**SHOW, "cover": Picture()}).json()["show"]
    Other, _, _, _ = Client(40)
    assert Other.get(f"/api/fun/anime/{Show['id']}/cover.jpg").status_code == 403


def test_each_show_has_the_four_countries():
    client, _, _, _ = Client()
    Show = client.post("/api/fun/anime", json=SHOW).json()["show"]
    assert [C["code"] for C in Show["clocks"]] == ["ES", "CO", "MX", "AR"]
    CO = Show["clocks"][1]
    assert CO["time"] == "21:00" and CO["shift"] == 0  # the server is UTC-5, like Colombia
    assert [Z["zone"] for Z in client.get("/api/fun/anime").json()["zones"]][0] == "Europe/Madrid"
