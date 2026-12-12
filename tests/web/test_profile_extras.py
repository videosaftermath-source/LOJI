"""More on the profile (core/profile_extras.py): the color, the records, the song and where you are."""

import asyncio
from datetime import timedelta

import pytest

from core import profile_extras as PX
from core.economy.service import EconomyService
from core.web.card import WebCard
from tests.web.test_app import G, Login, Setup


def Run(coro):
    return asyncio.run(coro)


async def Titled(song):
    return f"Tema {song['id']}"


def Client(balance=5000):
    client, db, app = Setup()
    Eco = EconomyService(db)
    if balance:
        Run(Eco.Add(G, 10, balance, "test"))
    app.state.backend.songs = PX.Songs(db, Eco, title=Titled)
    app.state.backend.card = WebCard(db, lambda t: (" ".join(str(t or "").split()) or None), lambda m: True, None)
    Drawn = []

    async def preview(member, changes):
        Drawn.append(changes)
        return b"RIFF....WEBP"

    app.state.backend.preview = preview
    Login(client)
    PX._SEEN.clear()
    return client, db, Eco, Drawn


# ---------------- color ----------------

def test_colors_are_read_in_hex():
    assert PX.ParseColor("#C41E28") == 0xC41E28 and PX.ParseColor("c41e28") == 0xC41E28 and PX.ParseColor("#fff") == 0xFFFFFF
    assert PX.ParseColor("") is None and PX.ParseColor(None) is None and PX.ParseColor("rol") is None
    for Bad in ("#12345", "rojo", "#gggggg", 0x1000000):
        with pytest.raises(PX.ProfileError):
            PX.ParseColor(Bad)


def test_the_color_is_saved_shown_and_reset():
    client, db, _, _ = Client()
    assert client.post("/api/me/card", json={"color": "#3498db"}).json()["color"] == "#3498db"
    assert client.get("/api/me").json()["color"] == "#3498db"
    assert client.post("/api/me/card", json={"color": "verde"}).status_code == 400
    assert client.post("/api/me/card", json={"color": ""}).json()["color"] is None  # back to the rank's
    assert "color" not in Run(db[PX.CARDS].find_one({"_id": f"{G}:10"}))


def test_the_preview_draws_what_you_try_without_saving():
    client, db, _, Drawn = Client()
    R = client.get("/api/me/card/preview", params={"bio": "  hola  ", "color": "#ff0000", "banner": "x"})
    assert R.status_code == 200 and R.headers["content-type"] == "image/webp"
    assert Drawn[-1] == {"bio": "hola", "color": 0xFF0000, "banner": "x"}
    assert client.get("/api/me/card/preview", params={"color": "nope"}).status_code == 400
    assert Run(db[PX.CARDS].find_one({"_id": f"{G}:10"})) is None


# ---------------- records ----------------

def test_records_with_the_place_and_a_crown_for_the_first():
    client, db, _, _ = Client()
    Run(db["plaza_sacks"].insert_many([{"_id": f"{G}:10", "guild_id": G, "best": 212}, {"_id": f"{G}:11", "guild_id": G, "best": 100}]))
    Run(db["plaza_cart"].insert_many([{"_id": f"{G}:10", "guild_id": G, "best": 300}, {"_id": f"{G}:11", "guild_id": G, "best": 900}]))
    Rec = {R["game"]: R for R in client.get("/api/me").json()["records"]}
    assert set(Rec) == {"sacos", "vias"}  # only the games they played
    assert Rec["sacos"]["rank"] == 1 and Rec["sacos"]["top"] and Rec["sacos"]["value"] == 212
    assert Rec["vias"]["rank"] == 2 and not Rec["vias"]["top"]
    assert {R["game"] for R in client.get("/api/members/11").json()["records"]} == {"sacos", "vias"}


# ---------------- song ----------------

@pytest.mark.parametrize("link, platform, embed", [
    ("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10", "youtube", "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"),
    ("youtu.be/dQw4w9WgXcQ", "youtube", "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"),
    ("https://music.youtube.com/watch?v=dQw4w9WgXcQ&list=x", "youtube", "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"),
    ("https://open.spotify.com/intl-es/track/4cOdK2wGLETKBW3PvgPWqT?si=abc", "spotify", "https://open.spotify.com/embed/track/4cOdK2wGLETKBW3PvgPWqT"),
    ("https://open.spotify.com/album/1DFixLWuPkv3KT3TnV35m3", "spotify", "https://open.spotify.com/embed/album/1DFixLWuPkv3KT3TnV35m3"),
    ("https://soundcloud.com/artista/una-cancion?si=1", "soundcloud", "https://w.soundcloud.com/player/?url=https%3A%2F%2Fsoundcloud.com%2Fartista%2Funa-cancion"),
])
def test_song_links_we_can_play(link, platform, embed):
    S = PX.ParseSong(link)
    assert S["platform"] == platform and S["embed"].startswith(embed)


@pytest.mark.parametrize("link", ["", "https://example.com/x", "https://youtube.com/channel/abc", "https://open.spotify.com/artist/xyz",
                                  "https://on.soundcloud.com/abc", "javascript:alert(1)", "https://soundcloud.com/solo-artista"])
def test_other_links_are_refused(link):
    with pytest.raises(PX.ProfileError):
        PX.ParseSong(link)


def test_putting_a_song_costs_1000_and_taking_it_off_is_free():
    client, db, Eco, _ = Client(balance=2500)
    R = client.post("/api/me/song", json={"link": "https://youtu.be/dQw4w9WgXcQ"}).json()
    assert R["balance"] == 1500 and R["song"]["title"] == "Tema dQw4w9WgXcQ"
    assert client.get("/api/me").json()["song"]["embed"].endswith("/embed/dQw4w9WgXcQ")
    assert client.get("/api/members/10").status_code == 200
    # the same one again is not charged twice
    assert client.post("/api/me/song", json={"link": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}).status_code == 400
    R = client.post("/api/me/song", json={"link": "https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT"}).json()
    assert R["balance"] == 500 and R["song"]["platform"] == "spotify"
    # not enough left for another
    R = client.post("/api/me/song", json={"link": "https://youtu.be/aaaaaaaaaaa"})
    assert R.status_code == 402 and "1.000" in R.json()["error"]
    assert client.post("/api/me/song", json={"link": None}).json() == {"song": None}
    assert client.get("/api/me").json()["song"] is None
    assert Run(Eco.Balance(G, 10)) == 500


def test_a_bad_link_costs_nothing():
    client, _, Eco, _ = Client(balance=2000)
    assert client.post("/api/me/song", json={"link": "https://example.com"}).status_code == 400
    assert Run(Eco.Balance(G, 10)) == 2000


# ---------------- where you are, when you were last seen ----------------

class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_last_seen_is_written_once_a_minute():
    from tests.web.test_app import DB

    db = DB()
    C = Clock()
    S = PX.Seen(db, clock=C)
    Run(S.Touch(G, 5, "discord"))
    First = Run(db[PX.SEEN].find_one({"_id": f"{G}:5"}))["at"]
    C.t = 30
    Run(S.Touch(G, 5, "discord"))
    assert Run(db[PX.SEEN].find_one({"_id": f"{G}:5"}))["at"] == First
    C.t = 61
    Run(S.Touch(G, 5, "discord"))
    assert Run(db[PX.SEEN].find_one({"_id": f"{G}:5"}))["at"] >= First
    St = Run(S.Status(G, 5))
    assert St["now"] is None and St["seen"]


def test_where_you_are_shows_live_and_then_expires():
    client, db, _, _ = Client()
    assert client.post("/api/me/where", json={"where": "sacos"}).json() == {"ok": True}
    S = client.get("/api/members/10").json()["status"]
    assert S["now"] == "Jugando a Atrapabolsas" and S["go"] == "/plaza/te" and S["seen"]
    assert client.post("/api/me/where", json={"where": "luna"}).status_code == 400
    # three minutes without news: only "last seen"
    Run(db[PX.SEEN].update_one({"_id": f"{G}:10"}, {"$set": {"where_at": PX.Now() - timedelta(minutes=4)}}))
    S = client.get("/api/members/10").json()["status"]
    assert S["now"] is None and S["seen"]
    client.post("/api/me/where", json={"where": "plaza"})
    client.post("/api/me/where", json={"where": None})
    assert client.get("/api/me").json()["status"]["now"] is None


def test_you_can_hide_it():
    client, _, _, _ = Client()
    client.post("/api/me/where", json={"where": "plaza"})
    Mine = client.post("/api/me/status", json={"hide": True}).json()
    assert Mine["hidden"] and Mine["now"] == "En la Plaza"  # you still see your own
    Theirs = client.get("/api/members/10").json()["status"]
    assert Theirs == {"hidden": True, "now": None, "where": None, "go": None, "seen": None}
    assert client.get("/api/me/card").json()["hide_status"] is True
    assert client.post("/api/me/status", json={"hide": False}).json()["hidden"] is False


def test_using_the_website_counts_as_seen():
    client, db, _, _ = Client()
    client.get("/api/me")
    assert Run(db[PX.SEEN].find_one({"_id": f"{G}:10"}))["web_at"]


def test_the_bot_hands_songs_the_coin_service():
    """Eco() is every economy service together; songs charge through its .economy (the coins)."""
    import pathlib

    for File in ("cogs/Modules/web.py", "cogs/Modules/Growth/cards.py"):
        Text = pathlib.Path(File).read_text()
        assert "PX.Songs(" in Text and "Eco())" not in Text.split("PX.Songs(", 1)[1].split("\n", 1)[0]
