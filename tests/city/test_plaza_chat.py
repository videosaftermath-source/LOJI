"""The Plaza's chat: what may be said, how a Discord message reads in the Plaza, and the website route."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

import pytest

from core.city import chat as C
from tests.city.test_city import G, Run, Web


def Chat(client, on=True):
    Chat_ = C.PlazaChat(client.db_)  # no bot: nothing goes to Discord, the rest is the same
    client.app.state.backend.plaza = Chat_  # app.state.backend: set by tests.city.test_city.Web
    if on:
        client.db_.db[C.COLLECTION].insert_one({"_id": G, "channel_id": 555, "webhook_id": 7, "webhook_token": "t"})
    return Chat_


@pytest.mark.parametrize("text", ["hola a todos", "un cocktail", "Penélope", "Vergara", "1.5 kilos", "¿vamos al puerto? 🎉"])
def test_normal_messages_go_through(text):
    assert C.Clean(text) == text


@pytest.mark.parametrize("text", ["mira https://x.y", "www.algo.com", "entra en discord.gg/abc", "jaja.com", "algo.xyz"])
def test_no_links(text):
    with pytest.raises(C.ChatError, match="enlaces"):
        C.Clean(text)


@pytest.mark.parametrize("text", ["porno", "pooorn", "p.o.r.n", "t3t4s", "PORNHUB", "manda nudes"])
def test_basic_nsfw_is_blocked(text):
    with pytest.raises(C.ChatError):
        C.Clean(text)


def test_insults_are_left_to_the_staff():
    assert C.Clean("eres un idiota") == "eres un idiota"


def test_length_spaces_and_mentions():
    assert C.Clean("  hola \n  mundo  ") == "hola mundo"
    with pytest.raises(C.ChatError):
        C.Clean("   ")
    with pytest.raises(C.ChatError, match="200"):
        C.Clean("a" * 201)
    assert "@everyone" not in C.Clean("@everyone hola")
    assert C.Clean("<@123> y <@&45> en <#6>") == "@123 y @&45 en #6"


def test_webhook_names_discord_accepts():
    assert C.WebhookName("Discord Fan") == "Disc0rd Fan"
    assert C.WebhookName("clyde") == "Clyd3"
    assert C.WebhookName("") == "Alguien"
    assert len(C.WebhookName("x" * 200)) == 80


def test_a_discord_message_in_the_plaza():
    M = NS(clean_content="mira <:gatito:123> y <a:baile:456>", attachments=[1], stickers=[])
    assert C.FromDiscord(M) == "mira :gatito: y :baile: 📷 imagen"
    assert C.FromDiscord(NS(clean_content="", attachments=[], stickers=[1])) == "🏷️ sticker"
    assert len(C.FromDiscord(NS(clean_content="a" * 500, attachments=[], stickers=[]))) == C.FROM_DISCORD_MAX


def test_say_from_the_website():
    client, _ = Web()
    Chat(client)
    assert client.get("/api/plaza/me").json()["chat"]["on"] is True
    R = client.post("/api/plaza/say", json={"text": "¡hola Plaza!"})
    assert R.status_code == 200
    M = R.json()
    assert M["text"] == "¡hola Plaza!" and M["id"] == "1" and M["name"] == "user1" and M["from"] == "plaza"
    # one message every 3 seconds
    assert client.post("/api/plaza/say", json={"text": "otra vez"}).status_code == 429
    assert client.post("/api/plaza/say", json={"text": "otra vez"}).json()["error"].startswith("Más despacio")


def test_rejected_messages_say_why_and_dont_count():
    client, _ = Web()
    Chat(client)
    R = client.post("/api/plaza/say", json={"text": "www.spam.com"})
    assert R.status_code == 400 and "enlaces" in R.json()["error"]
    assert client.post("/api/plaza/say", json={"text": "perdón"}).status_code == 200


def test_chat_off():
    client, _ = Web()
    Chat(client, on=False)
    assert client.get("/api/plaza/me").json()["chat"] == {"on": False}
    assert client.post("/api/plaza/say", json={"text": "hola"}).status_code == 409


def test_nobody_in_timeout_writes():
    client, _ = Web()
    Chat(client)
    client.guild_.get_member(1).timed_out_until = datetime.now(timezone.utc) + timedelta(minutes=5)
    R = client.post("/api/plaza/say", json={"text": "hola"})
    assert R.status_code == 403 and "timeout" in R.json()["error"]
    client.guild_.get_member(1).timed_out_until = datetime.now(timezone.utc) - timedelta(minutes=1)
    assert client.post("/api/plaza/say", json={"text": "hola"}).status_code == 200


def test_connect_and_disconnect_keep_the_cache_right():
    client, db = Web()
    Chat_ = Chat(client, on=False)

    class Hook:
        name, token, id = C.WEBHOOK_NAME, "tok", 99

    async def webhooks():
        return []

    async def create_webhook(name, reason):
        return Hook()

    Channel = NS(id=555, guild=NS(id=G), webhooks=webhooks, create_webhook=create_webhook)
    assert Run(Chat_.Get(G)) is None
    Run(Chat_.Connect(Channel))
    assert Run(Chat_.Get(G))["webhook_id"] == 99
    assert db.db[C.COLLECTION].find_one({"_id": G})["channel_id"] == 555
    Run(Chat_.Disconnect(G))
    assert Run(Chat_.Get(G)) is None
