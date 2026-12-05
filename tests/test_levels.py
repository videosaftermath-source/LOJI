import asyncio
import random
from types import SimpleNamespace as N

import pytest

from core import levels as L
from core.levels import SETTINGS

S = {**SETTINGS, "enabled": True, "channels": [9], "weekend_x": 1.0,  # tests mustn't depend on the day of the week
     "roles": [{"role": 101, "xp": 5000}, {"role": 102, "xp": 15000}, {"role": 103, "xp": 30000}],
     "multipliers": [{"role": 50, "x": 1.5}, {"role": 51, "x": 2.0}]}


def test_curve_grants_and_multipliers():
    assert L.Level(242091) == 59 and L.Level(0) == 0 and L.XpFor(10) == 6800  # the same as Tatsu: 242.091 XP = level 59
    assert L.Progress(6800 + 100) == (10, 100, L.XpFor(11) - L.XpFor(10))
    Rng = random.Random(3)
    assert all(10 <= L.Grant(S, 1.0, Rng) <= 190 for _ in range(500))
    assert L.Multiplier({50, 51}, S["multipliers"], False, 1.2) == 2.0  # the best one, they don't stack
    assert L.Multiplier({50}, S["multipliers"], True, 1.2) == 1.8 and L.Multiplier(set(), S["multipliers"], True, 1.2) == 1.2
    assert L.Bar(5, 10, 10) == "▰" * 5 + "▱" * 5


def test_reward_roles_replace_or_stack():
    assert L.RoleChanges(set(), 4000, S) == (set(), set())
    assert L.RoleChanges({101}, 16000, S) == ({102}, {101})  # only the highest
    assert L.RoleChanges({101, 102, 103}, 16000, S) == (set(), {101, 103})  # staff took XP away: back to the right one
    assert L.RoleChanges({101}, 31000, {**S, "stack": True}) == ({102, 103}, set())
    assert L.NextReward(16000, S)["role"] == 103 and L.NextReward(99999, S) is None


class Role:
    def __init__(self, id):
        self.id, self.mention, self.members = id, f"<@&{id}>", []
        self.colour = __import__("discord").Colour(0xBBA896)


class Member:
    def __init__(self, id, guild, roles=()):
        self.id, self.guild, self.bot = id, guild, False
        self.roles = [guild.roles[R] for R in roles]
        self.mention = f"<@{id}>"

    async def add_roles(self, *roles, reason=None):
        self.roles += [R for R in roles if R not in self.roles]

    async def remove_roles(self, *roles, reason=None):
        self.roles = [R for R in self.roles if R not in roles]


@pytest.fixture
def X(monkeypatch):
    import cogs.Modules.Growth.levels as lc
    import core.supporters as Sup
    from tests.economy.fakes import DB

    D = DB()
    monkeypatch.setattr(lc, "Db", lambda: D)

    async def Settings(guild_id):
        return S
    monkeypatch.setattr(lc, "Settings", Settings)
    from core.weekly import SETTINGS as WEEKLY
    Weekly = {**WEEKLY, "enabled": True}

    async def WeeklySettings(guild_id):
        return Weekly
    monkeypatch.setattr(lc, "WeeklySettings", WeeklySettings)
    monkeypatch.setattr(Sup, "IsSupporter", lambda g, u: False)
    monkeypatch.setattr(lc.discord, "Member", Member)
    Guild = N(id=1, roles={I: Role(I) for I in (101, 102, 103, 50, 51, 7)}, chunked=True)
    Guild.get_role = lambda i: Guild.roles.get(i)
    Cog = lc.Levels.__new__(lc.Levels)
    Cog.client, Cog.cooldown, Cog.jobs = None, {}, {}
    return N(lc=lc, D=D, G=Guild, Cog=Cog)


def run(c):
    return asyncio.run(c)


def test_chatting_gives_xp_once_per_cooldown_and_the_role(X):
    Ana = Member(5, X.G)
    Sent, Reactions = [], []

    def Message(channel_id=9):
        async def react(e):
            Reactions.append(e)

        async def send(text, **kw):
            Sent.append(text)
        return N(guild=X.G, author=Ana, webhook_id=None, channel=N(id=channel_id, parent_id=None, send=send), add_reaction=react)
    run(X.Cog.on_message(Message()))
    run(X.Cog.on_message(Message()))  # within 2 minutes: nothing
    Doc = run(X.D[L.LEVELS].find_one({"_id": "1:5"}))
    assert 10 <= Doc["xp"] <= 190 and Doc["messages"] == 1
    run(X.Cog.on_message(Message(channel_id=8)))  # a channel without XP
    X.Cog.cooldown.clear()
    run(X.D[L.LEVELS].update_one({"_id": "1:5"}, {"$set": {"xp": 5500}}))
    run(X.Cog.on_message(Message()))
    assert X.G.roles[101] in Ana.roles and "<@&101>" in Sent[-1] and "<@&102>" in Sent[-1]  # the role, and the next one
    assert Reactions == []  # points only: no level-up reactions, just the message when a role is won


def test_staff_xp_and_the_launch_steps(X, monkeypatch):
    Ana = Member(5, X.G, [101, 102])
    Old = Member(6, X.G, [103])
    for M in (Ana, Old):
        for R in M.roles:
            R.members.append(M)
    run(X.Cog.Give(Ana, S, None, 20000))  # staff gives 20.000: keeps 102 only
    assert X.G.roles[102] in Ana.roles and X.G.roles[101] not in Ana.roles
    monkeypatch.setattr(X.lc, "ROLE_DELAY", 0)
    Job = {"done": 0, "total": 0}
    run(X.Cog.StripRoles(X.G, Job))
    assert X.G.roles[103] not in Old.roles and X.G.roles[102] in Ana.roles  # what Ana earned with LOJI stays
    # Tatsu import (fake API: 2 pages)
    Pages = {0: [{"user_id": str(I), "score": 1000 * I, "rank": 200 - I} for I in range(100)], 100: [{"user_id": "6", "score": 9000, "rank": 1}]}

    async def Page(session, key, guild_id, offset):
        return Pages[offset]
    monkeypatch.setattr(X.lc, "TatsuPage", Page)
    monkeypatch.setattr(X.lc.L, "TATSU_DELAY", 0)

    async def Set(*a, **k):
        pass
    monkeypatch.setattr(X.lc, "Store", lambda: N(Set=Set))
    S["tatsu_key"] = "k"
    try:
        Job = {"done": 0}
        run(X.Cog.ImportTatsu(X.G, 1, Job))
    finally:
        S["tatsu_key"] = None
    assert Job["done"] == 101 and run(X.D[L.TATSU].count_documents({})) == 100  # user 6 appears twice: updated, not duplicated
    assert run(X.D[L.TATSU].find_one({"_id": "1:6"}))["score"] == 9000
    # Era Tatsu role for present people with enough points
    X.G.members = {5: Ana, 6: Old}
    X.G.get_member = lambda i: X.G.members.get(i)
    Era = {**S, "era_role": 7, "era_min": 5000}

    async def EraSettings(guild_id):
        return Era
    monkeypatch.setattr(X.lc, "Settings", EraSettings)
    Job = {"done": 0, "total": 0}
    run(X.Cog.GiveEra(X.G, Job))
    assert X.G.roles[7] in Old.roles and X.G.roles[7] in Ana.roles and Job["total"] == 2  # Ana had 5000 in Tatsu


def test_weekends_and_xp_events():
    from datetime import datetime, timedelta, timezone

    Saturday = datetime(2026, 12, 5, 18, 0, tzinfo=timezone.utc)  # 13:00 in UTC-5
    Friday = datetime(2026, 12, 5, 3, 0, tzinfo=timezone.utc)  # still Friday 22:00 in UTC-5
    assert L.TimeBonus(SETTINGS, Saturday) == (1.5, "fin de semana") and L.TimeBonus(SETTINGS, Friday) == (1.0, None)
    Launch = {**SETTINGS, "event_x": 2.0, "event_until": Saturday + timedelta(days=1)}
    assert L.TimeBonus(Launch, Saturday) == (2.0, "evento")  # the launch x2 wins over the weekend x1.5, they don't stack
    assert L.TimeBonus(Launch, Saturday + timedelta(days=2))[0] == 1.0  # the event is over (and it's Monday)
    assert L.TimeBonus({**SETTINGS, "weekend_x": 1}, Saturday)[0] == 1.0
    assert L.Level(242091, 68) == 59 and L.Level(242091, 150) == 40  # a wider curve: fewer levels for the same XP


def test_leveled_roles_list(X):
    Ana = Member(5, X.G)
    X.G.icon = None
    run(X.D[L.LEVELS].insert_one({"_id": "1:5", "guild_id": 1, "user_id": 5, "xp": 16000}))
    Sent = []

    async def Send(embed=None, **kw):
        Sent.append(embed)
    I = N(guild=X.G, user=Ana, response=N(send_message=Send))
    run(X.lc.Levels.leveledroles.callback(X.Cog, I))
    E = Sent[0]
    Lines = E.description.splitlines()[-3:]
    assert "✓ <@&101>" in Lines[0] and "✓ <@&102>" in Lines[1] and "▸ <@&103>" in Lines[2] and "30.000" in Lines[2]
    assert "te faltan **14.000**" in E.fields[0].value and "<@&51>: **x2**" in E.fields[1].value
