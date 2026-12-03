import asyncio
from datetime import timedelta
from types import SimpleNamespace as N

import pytest

from core import vip
from core.vip import SETTINGS, TIERS

S = {**SETTINGS, "role_icono": 101, "role_estrella": 102, "role_leyenda": 103, "historic_role": 200}


def test_tiers_and_the_margin():
    T0 = vip.Now()
    assert vip.Highest({101, 5}, S) == "icono" and vip.Highest({101, 103}, S) == "leyenda" and vip.Highest({5}, S) is None
    assert vip.Effective({"tier": "icono"}, "leyenda", T0) == ("leyenda", None, False)  # going up: at once
    assert vip.Effective({"tier": "leyenda"}, None, T0) == ("leyenda", T0, False)  # going down: 3 days of margin
    assert vip.Effective({"tier": "leyenda", "dropped_at": T0 - timedelta(days=2)}, "icono", T0)[0] == "leyenda"
    assert vip.Effective({"tier": "leyenda", "dropped_at": T0 - timedelta(days=3)}, "icono", T0) == ("icono", None, True)
    assert vip.Effective({"tier": "leyenda", "dropped_at": T0 - timedelta(days=1)}, "leyenda", T0) == ("leyenda", None, False)  # it came back
    assert vip.Trim([1, 2, 3, 4], 2) == ([1, 2], [3, 4])  # the last ones added go first
    assert vip.CoinsDue({}, "icono", T0) and not vip.CoinsDue({"coins_at": T0 - timedelta(days=29)}, "icono", T0)
    assert vip.CoinsDue({"coins_at": T0 - timedelta(days=30)}, "icono", T0) and not vip.CoinsDue({}, None, T0)
    assert vip.PetsLeft({"pets": ["A"]}, "leyenda") == 2 and vip.PetsLeft({"pets": ["A", "B"]}, "icono") == 0  # picks are forever
    assert vip.GiftDue({"gift": {"until": T0 - timedelta(seconds=1)}}, T0) and not vip.GiftDue({"gift": None}, T0)
    assert vip.ParseColor("#E3C567") == 0xE3C567 and vip.ParseColor("") is None
    with pytest.raises(ValueError):
        vip.ParseColor("rojo")
    assert vip.AnchorPosition(10, 50) == 9 and vip.AnchorPosition(60, 50) == 49 and vip.AnchorPosition(None, 50) is None
    assert [TIERS[T]["share"] for T in vip.ORDER] == [10, 13, 16] and [TIERS[T]["coins"] for T in vip.ORDER] == [1500, 5000, 7500]
    assert [TIERS[T]["pets"] for T in vip.ORDER] == [1, 2, 3] and [TIERS[T]["multiplier"] for T in vip.ORDER] == [1.5, 2.0, 3.0]


def test_the_economy_sees_the_tier():
    from core.economy.boost import EarningsMultiplier

    vip.Remember(1, S)
    Config = {"booster": {"enabled": True, "multiplier": 1.3}}
    Guild = N(id=1)
    Estrella = N(guild=Guild, id=900001, roles=[N(id=102)], premium_since=None)
    Nobody = N(guild=Guild, id=900002, roles=[], premium_since=None)
    Booster = N(guild=Guild, id=900003, roles=[N(id=101)], premium_since=object())
    assert vip.MemberTier(Estrella) == "estrella" and vip.BoosterPerks(Estrella) and not vip.BoosterPerks(Booster)
    assert EarningsMultiplier(Estrella, Config) == 2.0  # the tier's x2 (it also counts as a booster, but they don't stack)
    assert EarningsMultiplier(Booster, Config) == 1.5  # Ícono x1.5 beats the booster x1.3
    assert EarningsMultiplier(Nobody, Config) == 1.0


# ---------------- the cog, with fake Discord objects ----------------


class Role:
    def __init__(self, id, guild):
        self.id, self.guild, self.deleted = id, guild, False
        self.mention = f"<@&{id}>"

    async def delete(self, reason=None):
        self.deleted = True
        self.guild.roles.pop(self.id, None)


class Member:
    def __init__(self, id, guild, roles=()):
        self.id, self.guild, self.bot = id, guild, False
        self.roles = [guild.roles[R] for R in roles]
        self.mention, self.dms = f"<@{id}>", []

    async def add_roles(self, *roles, reason=None):
        self.roles += [R for R in roles if R not in self.roles]

    async def remove_roles(self, *roles, reason=None):
        self.roles = [R for R in self.roles if R not in roles]

    async def send(self, content=None, embed=None):
        self.dms.append(content or embed.title)


class Channel:
    def __init__(self, id, guild):
        self.id, self.guild, self.members, self.deleted = id, guild, [], False

    async def delete(self, reason=None):
        self.deleted = True
        self.guild.channels.pop(self.id, None)


class Guild:
    def __init__(self):
        self.id, self.name, self.emojis, self.icon = 1, "Sótano", [], None
        self.roles = {}
        self.members, self.channels = {}, {}
        for R in (101, 102, 103, 200, 300):
            self.roles[R] = Role(R, self)

    def get_role(self, i):
        return self.roles.get(i)

    def get_member(self, i):
        return self.members.get(i)

    def get_channel(self, i):
        return self.channels.get(i)


@pytest.fixture
def Setup(monkeypatch):
    import cogs.Modules.Community.vip as vc
    import core.bot.Module as Module
    import core.economy.service as Service
    from tests.economy.fakes import DB

    D = DB()
    monkeypatch.setattr(vc, "Db", lambda: D)

    async def Settings(guild_id):
        vip.Remember(guild_id, S)
        return S
    monkeypatch.setattr(vc, "Settings", Settings)

    async def On(guild_id, module):
        return True
    monkeypatch.setattr(Module, "ModuleCheck", On)
    Paid = []

    class Eco:
        async def Add(self, guild_id, user_id, amount, reason, **kw):
            Paid.append((user_id, amount))
    monkeypatch.setattr(Service, "Economy", lambda: Eco())
    Cog = vc.Vip.__new__(vc.Vip)
    Cog.client = N(get_cog=lambda name: None)
    Cog.locks, Cog.mentions, Cog.cooldown, Cog.empty = {}, {}, {}, {}
    G = Guild()
    return N(vc=vc, D=D, Cog=Cog, G=G, Paid=Paid)


def run(coro):
    return asyncio.run(coro)


def test_a_new_tier_is_welcomed_and_paid_once(Setup):
    X = Setup
    Ana = X.G.members[5] = Member(5, X.G, [103])
    run(X.Cog.Sync(X.G, 5, Ana, S))
    assert "Leyenda" in Ana.dms[0] and X.Paid == [(5, 7500)]
    run(X.Cog.Sync(X.G, 5, Ana, S))  # the periodic check again: no second welcome, no second payment
    assert len(Ana.dms) == 1 and X.Paid == [(5, 7500)]
    Doc = run(X.D[vip.MEMBERS].find_one({"_id": "1:5"}))
    assert Doc["tier"] == "leyenda" and Doc["dropped_at"] is None


def test_losing_the_tier_waits_3_days_then_cleans_up(Setup):
    X = Setup
    G = X.G
    Owner = G.members[5] = Member(5, G, [102])
    Custom = G.roles[300]
    Friends = [Member(10 + I, G, [300]) for I in range(3)]
    for F in Friends:
        G.members[F.id] = F
    Voice = G.channels[400] = Channel(400, G)
    run(X.D[vip.MEMBERS].insert_one({"_id": "1:5", "guild_id": 1, "user_id": 5, "tier": "estrella", "role": 300,
                                     "shares": [F.id for F in Friends], "voice": 400, "coins_at": vip.Now()}))
    Owner.roles = []  # Ko-fi took the role away
    run(X.Cog.Sync(G, 5, Owner, S))
    Doc = run(X.D[vip.MEMBERS].find_one({"_id": "1:5"}))
    assert Doc["dropped_at"] and not Custom.deleted and not Voice.deleted  # the margin: nothing removed
    assert "3 días" in Owner.dms[-1]
    run(X.D[vip.MEMBERS].update_one({"_id": "1:5"}, {"$set": {"dropped_at": vip.Now() - timedelta(days=3, minutes=1)}}))
    run(X.Cog.Sync(G, 5, Owner, S))
    Doc = run(X.D[vip.MEMBERS].find_one({"_id": "1:5"}))
    assert Custom.deleted and Voice.deleted and Doc["role"] is None and Doc["voice"] is None and Doc["tier"] is None


def test_going_down_a_tier_trims_the_last_ones_added(Setup):
    X = Setup
    G = X.G
    Owner = G.members[5] = Member(5, G, [101])  # now Ícono (10), was Leyenda (16)
    Custom, Historic = G.roles[300], G.roles[200]
    People = []
    for I in range(14):
        M = G.members[100 + I] = Member(100 + I, G, [300, 200] if I < 2 else [300])
        People.append(M)
    run(X.D[vip.MEMBERS].insert_one({"_id": "1:5", "guild_id": 1, "user_id": 5, "tier": "leyenda", "role": 300,
                                     "shares": [M.id for M in People], "historic": [100, 101], "coins_at": vip.Now(),
                                     "dropped_at": vip.Now() - timedelta(days=4)}))
    run(X.Cog.Sync(G, 5, Owner, S))
    Doc = run(X.D[vip.MEMBERS].find_one({"_id": "1:5"}))
    assert Doc["tier"] == "icono" and Doc["shares"] == [M.id for M in People[:10]]
    assert all(Custom in M.roles for M in People[:10]) and not any(Custom in M.roles for M in People[10:])
    assert Doc["historic"] == [] and Historic not in People[0].roles  # Ícono can't share the Histórico
    assert not Custom.deleted


def test_a_gift_ends_by_itself(Setup):
    X = Setup
    G = X.G
    Eva = G.members[7] = Member(7, G, [102])
    run(X.D[vip.MEMBERS].insert_one({"_id": "1:7", "guild_id": 1, "user_id": 7, "tier": "estrella", "coins_at": vip.Now(),
                                     "gift": {"tier": "estrella", "until": vip.Now() - timedelta(minutes=1), "by": 1}}))
    run(X.Cog.Sync(G, 7, Eva, S))
    Doc = run(X.D[vip.MEMBERS].find_one({"_id": "1:7"}))
    assert G.roles[102] not in Eva.roles and Doc["gift"] is None


def test_mentions_get_the_reaction_and_reply_once_a_minute(Setup):
    X = Setup
    G = X.G
    vip.Remember(1, S)
    Leyenda = Member(5, G, [103])
    Reactions, Replies = [], []

    class Message:
        def __init__(self, author):
            self.guild, self.author, self.mentions, self.channel = G, author, [Leyenda], N(id=9)

        async def add_reaction(self, e):
            Reactions.append(e)

        async def reply(self, text, **kw):
            Replies.append(text)
    X.Cog.mentions = {1: {5: {"emoji": "👑", "text": "está ocupada, vuelve luego"}}}
    Other = Member(8, G)
    run(X.Cog.on_message(Message(Other)))
    run(X.Cog.on_message(Message(Other)))  # within the minute: nothing
    assert Reactions == ["👑"] and Replies == ["está ocupada, vuelve luego"]
    run(X.Cog.on_message(Message(Leyenda)))  # mentioning themselves: nothing
    assert len(Replies) == 1


def test_sharing_the_custom_role_up_to_the_limit(Setup):
    X = Setup
    G = X.G
    Owner = G.members[5] = Member(5, G, [101, 300])  # Ícono: up to 10
    run(X.D[vip.MEMBERS].insert_one({"_id": "1:5", "guild_id": 1, "user_id": 5, "tier": "icono", "role": 300, "shares": list(range(1000, 1009))}))
    Said = []

    class Followup:
        async def send(self, text=None, **kw):
            Said.append(text)

    class Response:
        async def defer(self, **kw):
            pass
    I = N(guild=G, user=Owner, followup=Followup(), response=Response())
    Friend, Extra = Member(50, G), Member(51, G)
    run(X.Cog.Share(I, Friend, True, "shares"))
    assert G.roles[300] in Friend.roles and "10/10" in Said[-1]
    run(X.Cog.Share(I, Extra, True, "shares"))
    assert G.roles[300] not in Extra.roles and "máximo" in Said[-1]  # the 11th: no
    run(X.Cog.Share(I, Friend, False, "shares"))
    assert G.roles[300] not in Friend.roles and "9/10" in Said[-1]
    run(X.Cog.Share(I, Friend, True, "historic"))
    assert "Leyenda" in Said[-1]  # the Histórico is only for Leyenda
