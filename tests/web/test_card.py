"""The profile card from the website (core/web/card.py): the phrase, the banner and your own banner."""

import io
from datetime import datetime, timedelta, timezone

from PIL import Image

from core import rank_card as R
from core.web.card import WebCard
from core.web.profile import CARDS, Key
from tests.web.test_app import G, Login, Setup


def Png(w=1600, h=700):
    Out = io.BytesIO()
    Image.new("RGB", (w, h), (200, 30, 40)).save(Out, "PNG")
    return Out.getvalue()


def Card(can=True):
    client, db, app = Setup()
    sent = []

    async def submit(member, data):
        sent.append((member.id, data))
        return "Enviado al staff."

    def clean(text):
        text = " ".join(str(text or "").split())[:120]
        return text or None

    app.state.backend.card = WebCard(db, clean, lambda m: can, submit)
    Login(client)
    return client, db, sent


def test_reading_your_card_lists_the_banners():
    client, _, _ = Card()
    R_ = client.get("/api/me/card").json()
    assert R_["banner"] == R.DEFAULT_BANNER and R_["bio"] is None
    assert [P["id"] for P in R_["presets"]] == [I for I, _ in R.BANNER_LIST]
    assert R_["can_custom"] is True and R_["has_custom"] is False and R_["pending"] is False


def test_saving_the_phrase_and_a_banner():
    client, db, _ = Card()
    Pick = R.BANNER_LIST[3][0]
    R_ = client.post("/api/me/card", json={"bio": "  hola   mundo ", "banner": Pick}).json()
    assert R_["bio"] == "hola mundo" and R_["banner"] == Pick
    assert client.get("/api/me/card").json()["banner"] == Pick
    assert client.post("/api/me/card", json={"bio": ""}).json()["bio"] is None


def test_bad_changes_are_refused():
    client, _, _ = Card()
    assert client.post("/api/me/card", json={"banner": "nope"}).status_code == 400
    assert client.post("/api/me/card", json={}).status_code == 400
    assert client.post("/api/me/card", json={"bio": 5}).status_code == 400
    assert client.post("/api/me/card", json={"banner": "custom"}).status_code == 404


def test_your_own_banner_needs_the_perk():
    client, _, sent = Card(can=False)
    assert client.post("/api/me/card/upload", content=Png()).status_code == 403
    assert client.post("/api/me/card", json={"banner": "custom"}).status_code == 403
    assert sent == []


def test_uploading_sends_it_to_staff_once_in_a_while():
    client, db, sent = Card()
    assert client.post("/api/me/card/upload", content=b"not an image").status_code == 400
    assert client.post("/api/me/card/upload", content=Png(300, 100)).status_code == 400
    R_ = client.post("/api/me/card/upload", content=Png())
    assert R_.status_code == 200 and R_.json()["note"] == "Enviado al staff."
    assert len(sent) == 1 and sent[0][0] == 10
    assert Image.open(io.BytesIO(sent[0][1])).size == (1500, 600)


def test_uploading_again_right_away_waits():
    client, db, sent = Card()
    import asyncio

    asyncio.run(db[CARDS].update_one(
        {"_id": Key(G, 10)}, {"$set": {"pending": b"x", "pending_at": datetime.now(timezone.utc) - timedelta(seconds=30)}}, upsert=True))
    assert client.post("/api/me/card/upload", content=Png()).status_code == 429
    assert sent == []


def test_an_approved_banner_can_be_picked_back():
    client, db, _ = Card()
    import asyncio

    asyncio.run(db[CARDS].update_one(
        {"_id": Key(G, 10)}, {"$set": {"custom": b"jpeg", "banner": R.BANNER_LIST[1][0]}}, upsert=True))
    assert client.get("/api/me/card").json()["has_custom"] is True
    assert client.post("/api/me/card", json={"banner": "custom"}).json()["banner"] == "custom"


def test_without_the_card_service_it_says_so():
    client, _, _ = Setup()
    Login(client)
    assert client.get("/api/me/card").status_code == 503
