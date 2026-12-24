import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as N

import pytest

from core.staff import reviews as R


def test_week_reminder_and_report():
    S = {**R.SETTINGS}
    Sunday = datetime(2026, 12, 28, 4, 59, tzinfo=timezone.utc)  # Sunday 23:59 in UTC-5
    Week, Close = R.Week(datetime(2026, 12, 24, tzinfo=timezone.utc), S, -5)
    assert Close == Sunday and Week == "2026-12-28T04:59"
    S["next_close"] = Close
    assert not R.RemindNow(Close - timedelta(hours=25), S) and R.RemindNow(Close - timedelta(hours=2), S)
    assert not R.RemindNow(Close - timedelta(hours=2), {**S, "reminded": Week})  # once a week
    assert R.Due(Close, S) and not R.Due(Close - timedelta(minutes=1), S)
    Assign = [{"supervisor": 1, "helper": 10}, {"supervisor": 1, "helper": 11}, {"supervisor": 2, "helper": 12}]
    Notes = [{"supervisor": 1, "helper": 10, "text": "Muy activo"}, {"supervisor": 2, "helper": 99, "text": "Ya no está a mi cargo"}]
    assert R.Pending(Assign, Notes) == {1: [11], 2: [12]}
    assert R.Report(Assign, Notes) == {1: [(10, "Muy activo"), (11, None)], 2: [(12, None), (99, "Ya no está a mi cargo")]}
    assert R.CleanText("  hola @everyone ") == "hola @\u200beveryone"


class Member:
    def __init__(self, id, roles=(), admin=False):
        self.id, self.display_name, self.mention, self.bot = id, f"U{id}", f"<@{id}>", False
        self.roles = [N(id=R_) for R_ in roles]
        self.guild_permissions = N(administrator=admin)
        self.display_avatar = N(url="x")
        self.dms = []

    async def send(self, text=None, **kw):
        self.dms.append(text)


@pytest.fixture
def X(monkeypatch):
    import cogs.Modules.applications as ac
    import cogs.Modules.staffreviews as rc
    from core import applications as A
    from core.levels import SETTINGS as LEVELS
    from tests.economy.fakes import DB

    D = DB()
    monkeypatch.setattr(rc, "Db", lambda: D)
    Config = {"staffreviews": {**R.SETTINGS}, "levels": {**LEVELS, "utc_offset": -5}, "applications": {**A.SETTINGS, "reviewers": [90]}}

    class Store:
        async def Get(self, guild_id):
            return Config

        async def Set(self, guild_id, section, changes):
            Config[section] = {**Config[section], **changes}
    monkeypatch.setattr(rc, "Store", Store)
    monkeypatch.setattr(ac, "Store", Store)
    Posted = []

    class Channel:
        id, name, mention = 55, "comentarios", "<#55>"

        async def send(self, embeds=None, **kw):
            Posted.append(embeds)
    People = {I: Member(I) for I in (10, 11, 12)}
    People[1], People[2], People[3] = Member(1), Member(2), Member(3, [90])
    Guild = N(id=8, name="Sótano", get_member=lambda i: People.get(i), get_channel=lambda i: Channel() if i == 55 else None)
    for P in People.values():
        P.guild = Guild
    Cog = rc.Reviews.__new__(rc.Reviews)
    Cog.client = N(guilds=[Guild])
    Clock = {"now": datetime(2026, 12, 24, 12, tzinfo=timezone.utc)}
    monkeypatch.setattr(rc, "Now", lambda: Clock["now"])
    return N(rc=rc, D=D, Config=Config, G=Guild, P=People, Cog=Cog, Posted=Posted, Clock=Clock, Channel=Channel)


def Inter(guild, user):
    Said = []

    async def Send(content=None, embed=None, view=None, **kw):
        Said.append(content if content else embed)
    return N(guild=guild, user=user, type=None, message=None, response=N(send_message=Send, edit_message=Send)), Said


def run(c):
    return asyncio.run(c)


def test_assign_comment_and_close(X):
    P, G = X.P, X.G
    I, Said = Inter(G, P[1])
    run(X.Cog.Assign(I, P[1], [P[10]]))
    assert "Solo el **Consejo Supremo**" in Said[-1]  # a plain member can't assign
    Boss, BSaid = Inter(G, P[3])
    run(X.Cog.Assign(Boss, P[1], [P[10], P[11]]))
    run(X.Cog.Assign(Boss, P[2], [P[12]]))
    assert "**2** helpers" in BSaid[0]
    run(X.Cog.SetChannel(Boss, X.Channel()))
    Close = X.Config["staffreviews"]["next_close"]
    # P2 can't comment on P1's helpers; P1 can
    I2, Said2 = Inter(G, P[2])
    run(X.Cog.Save(I2, 10, "intruso"))
    assert "ya no está a tu cargo" in Said2[-1]
    run(X.Cog.Save(I, 10, "Muy activo esta semana"))
    run(X.Cog.Save(I, 10, "Muy activo esta semana, atendió 5 tickets"))  # edited, not duplicated
    assert run(X.D[R.NOTES].count_documents({})) == 1
    # Reminder the day before, only to who has pending ones
    X.Clock["now"] = Close - timedelta(hours=3)
    run(X.Cog.Check(G))
    assert "1 helper" in P[1].dms[-1] and "U11" in P[1].dms[-1] and "1 helper" in P[2].dms[-1]
    run(X.Cog.Check(G))
    assert len(P[1].dms) == 1  # once
    # The close posts everything, missing ones included, and a new week starts
    X.Clock["now"] = Close + timedelta(minutes=2)
    run(X.Cog.Check(G))
    Embeds = X.Posted[-1]
    Text = " ".join(F.value for E in Embeds for F in E.fields)
    assert "atendió 5 tickets" in Text and "Sin comentario" in Text and len(Embeds) == 3
    assert X.Config["staffreviews"]["next_close"] == Close + timedelta(days=7)
    run(X.Cog.Check(G))
    assert len(X.Posted) == 1
    # Reassigning moves the helper to the new supervisor
    run(X.Cog.Assign(Boss, P[2], [P[10]]))
    assert "antes con <@1>" in BSaid[-1] and run(X.rc.MyHelpers(8, 1)) == [11]


def test_avatar_only_for_boosters_and_vip(X, monkeypatch):
    from core import vip

    monkeypatch.setattr(vip, "MemberTier", lambda m: None)
    Who = Member(1)
    Who.premium_since = None
    X.G.premium_subscriber_role = None
    Who.guild = X.G
    I, Said = Inter(X.G, Who)
    Target = N(id=5, avatar=None, default_avatar=N(with_size=lambda s: N(url="https://a/1.png")), guild_avatar=None, display_name="Ana",
               color=N(value=0))
    import core.mail.config as C
    import core.supporters as Sup

    class Mail:
        async def Get(self, guild_id):
            return {"staff_role": 70, "offices": {}}
    monkeypatch.setattr(C, "Mail", lambda: Mail())
    run(X.rc.Reviews.avatar.callback(X.Cog, I, Target))
    assert "boostean" in Said[-1]
    Who.roles = [N(id=70)]  # staff
    assert run(X.rc.CanAvatar(Who))
    Who.roles = []
    monkeypatch.setattr(Sup, "IsSupporter", lambda g, u: True)  # tag or vanity
    assert run(X.rc.CanAvatar(Who))
    monkeypatch.setattr(Sup, "IsSupporter", lambda g, u: False)
    monkeypatch.setattr(vip, "MemberTier", lambda m: "icono")
    Sent = []

    async def Send(embeds=None, **kw):
        Sent.append(embeds)
    I.response.send_message = Send
    run(X.rc.Reviews.avatar.callback(X.Cog, I, Target, Target))
    assert len(Sent[-1]) == 1 and Sent[-1][0].image.url == "https://a/1.png"  # the same person twice: once
