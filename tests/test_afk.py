import asyncio
from datetime import timedelta
from types import SimpleNamespace as N

import pytest

from core import afk
from core.afk import AfkNick, CleanReason, Duration


def test_nick_duration_reason():
    assert AfkNick("Vince Charlotte") == "[AFK] Vince Charlotte" and AfkNick("[AFK] Vince") == "[AFK] Vince"
    assert len(AfkNick("x" * 40)) == 32
    assert Duration(5491) == "1 h 31 min" and Duration(40) == "40 s" and Duration(300) == "5 min"
    assert Duration(2 * 86400 + 3 * 3600 + 120) == "2 días 3 h"
    assert CleanReason("  a   comer  ") == "a comer" and CleanReason("   ") is None and len(CleanReason("x" * 500)) == 200


class Member:
    def __init__(self, id, guild, name, nick=None):
        self.id, self.guild, self.bot, self.nick, self.name = id, guild, False, nick, name
        self.mention = f"<@{id}>"
        self.top_role = 1
        self.display_avatar = N(url="https://x/a.png")

    @property
    def display_name(self):
        return self.nick or self.name

    async def edit(self, nick=None, reason=None):
        self.nick = nick


@pytest.fixture
def X(monkeypatch):
    import cogs.Modules.afk as ac
    import discord
    from tests.economy.fakes import DB

    D = DB()
    monkeypatch.setattr(ac, "Db", lambda: D)
    monkeypatch.setattr(ac.discord, "Member", Member)  # the isinstance check on mentions
    Guild = N(id=1, owner_id=999, me=N(top_role=10, guild_permissions=N(manage_nicknames=True), display_avatar=N(url="https://x/b.png")))
    Cog = ac.Afk.__new__(ac.Afk)
    Cog.client, Cog.away, Cog.cooldown = None, {}, {}
    return N(ac=ac, D=D, G=Guild, Cog=Cog, discord=discord)


def run(c):
    return asyncio.run(c)


def test_the_whole_afk(X):
    Vince = Member(5, X.G, "Vince")
    Ana = Member(6, X.G, "Ana")
    Sent = []

    class Response:
        async def send_message(self, embed=None, **kw):
            Sent.append(embed.description)
    run(X.ac.Afk.afk.callback(X.Cog, N(guild=X.G, user=Vince, response=Response()), "a comer"))
    assert Vince.nick == "[AFK] Vince" and "ahora está AFK" in Sent[0] and "a comer" in Sent[0]

    Replies = []

    def Message(author, mentions, id):
        async def reply(embed=None, **kw):
            Replies.append((id, embed))
        return N(guild=X.G, author=author, webhook_id=None, mentions=mentions, id=id, channel=N(id=9),
                 jump_url=f"https://discord.com/channels/1/9/{id}", reply=reply)
    run(X.Cog.on_message(Message(Ana, [Vince], 100)))
    run(X.Cog.on_message(Message(Ana, [Vince], 101)))  # within 30 s in the same channel: recorded, no second notice
    assert len(Replies) == 1 and "está AFK" in Replies[0][1].description and "a comer" in Replies[0][1].description
    Doc = run(X.D[afk.COLLECTION].find_one({"_id": "1:5"}))
    assert [M["message_id"] for M in Doc["mentions"]] == [100, 101]

    run(X.Cog.on_message(Message(Vince, [], 102)))  # right after /afk: still away
    assert run(X.D[afk.COLLECTION].find_one({"_id": "1:5"}))
    run(X.D[afk.COLLECTION].update_one({"_id": "1:5"}, {"$set": {"since": afk.Now() - timedelta(hours=1, minutes=31)}}))
    run(X.Cog.on_message(Message(Vince, [], 103)))
    Back = Replies[-1][1]
    assert Replies[-1][0] == 103 and Back.title == "De vuelta, Vince" and "1 h 31 min" in Back.description
    assert "Te mencionaron 2 veces" in Back.description and "https://discord.com/channels/1/9/101" in Back.description
    assert Vince.nick is None and not run(X.D[afk.COLLECTION].find_one({"_id": "1:5"}))  # nickname back
    run(X.Cog.on_message(Message(Ana, [Vince], 104)))
    assert len(Replies) == 2  # not AFK anymore: no notice


def test_custom_emojis_stay_whole():
    from core.afk import Safe

    assert Safe("a *comer* <:ESS_moneda:1573482755088711700> y <a:baile_x:123456789012345678>") == \
        "a \\*comer\\* <:ESS_moneda:1573482755088711700> y <a:baile_x:123456789012345678>"


def test_external_emojis_are_copied_once(X, monkeypatch):
    import aiohttp

    Made = []

    class Response:
        status = 200

        async def read(self):
            return b"png"

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            pass

    class Session:
        def __init__(self, *a, **k):
            pass

        def get(self, url):
            return Response()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            pass
    monkeypatch.setattr(aiohttp, "ClientSession", Session)

    async def Create(name, image):
        Made.append(name)
        return f"<:{name}:999999999999999999>"
    X.Cog.client = N(get_emoji=lambda i: object() if i == 111111111111111111 else None, create_application_emoji=Create)
    Text = "volviendo <:mio:111111111111111111> <:ajeno_x:222222222222222222>"
    Out = run(X.Cog.Emojis(Text))
    assert Out == "volviendo <:mio:111111111111111111> <:e222222222222222222:999999999999999999>" and Made == ["e222222222222222222"]
    assert run(X.Cog.Emojis(Text)) == Out and len(Made) == 1  # reused, not uploaded again
