import asyncio
import io
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as N

import pytest
from PIL import Image

from core import karma as K
from core import weekly as W
from core.levels import SETTINGS as LEVELS

T = datetime(2026, 12, 5, 18, 0, tzinfo=timezone.utc)  # Saturday, 13:00 in UTC-5


def test_karma_rules():
    S = dict(K.SETTINGS)
    assert K.Allowance(False, None, S) == 3 and K.Allowance(True, None, S) == 5 and K.Allowance(True, "icono", S) == 7
    Levels = {"roles": [{"role": 102, "xp": 15000}, {"role": 101, "xp": 5000}]}
    assert K.RequiredRole(S, Levels) == 101 and K.RequiredRole({**S, "role": 9}, Levels) == 9  # Visitante by default
    assert K.DayStart(T, -5) == datetime(2026, 12, 5, 5, 0, tzinfo=timezone.utc)
    assert K.CleanReason("gracias <@1> https://x.y  !! ") == "gracias !!"


def test_weekly_dates_and_prizes():
    S = dict(W.SETTINGS)
    Close = W.NextClose(T, S, -5)
    assert Close == datetime(2026, 12, 7, 4, 59, tzinfo=timezone.utc)  # Sunday 23:59 in UTC-5
    assert W.NextClose(Close, S, -5) == Close + timedelta(days=7)  # strictly after
    assert W.CurrentWeek(T, {**S, "next_close": Close}, -5) == W.WeekId(Close)
    assert W.CurrentWeek(Close + timedelta(minutes=1), {**S, "next_close": Close}, -5) == W.WeekId(Close + timedelta(days=7))  # overdue: next week
    assert W.ParseDay("Miércoles") == 2 and W.ParseDay("dom") == 6 and W.ParseTime("9:5") == (9, 5)
    with pytest.raises(ValueError):
        W.ParseTime("25:00")
    Bonus = {**S, "bonus": {"5": 1.2}, "bonus_until": T + timedelta(days=1)}
    assert W.Bonus(Bonus, 5, T) == 1.2 and W.Bonus(Bonus, 6, T) == 1.0 and W.Bonus(Bonus, 5, T + timedelta(days=2)) == 1.0
    # The podium prize multiplies coins (economy), not points
    from types import SimpleNamespace as NS

    from core.economy import boost
    W.Remember(77, {**Bonus, "enabled": True, "bonus_until": W.Now() + timedelta(days=1)})
    try:
        Cfg = {"booster": {"enabled": False, "multiplier": 1.3}}
        Who = NS(id=5, guild=NS(id=77), roles=[], premium_since=None)
        assert W.CoinBonus(77, 5) == 1.2 and W.CoinBonus(77, 6) == 1.0 and boost.EarningsMultiplier(Who, Cfg) == 1.2
    finally:
        W.Remember(77, None)
    assert W.CoinBonus(77, 5) == 1.0
    assert W.Prize(S, 1)["coins"] == 5000 and W.Prize(S, 8) == {"roles": [], "coins": 0, "x": 1.0}
    assert W.Prize({"prizes": [{"role": 7, "coins": 1}]}, 1)["roles"] == [7]  # prizes saved before (one role) still work
    assert W.PrizeRoles({"roles": [1, 2, 2, 3, 4]}) == [1, 2, 3] and W.AllPrizeRoles({"prizes": [{"roles": [1, 2]}, {"role": 5}]}) == {1, 2, 5}


def test_podium_image():
    from core import rank_card as R

    Data = R.DrawPodium(R.BannerImage("07_geometrico_seigaiha"), [(None, "Ana ♡", 500), (None, "Luis 🪭", 300)], "TOP SEMANAL", "x")
    assert Image.open(io.BytesIO(Data)).size == (1500, 780)


# ---------------- the cogs ----------------


class Member:
    def __init__(self, id, guild, roles=(), booster=False):
        self.id, self.guild, self.bot = id, guild, False
        self.roles = [guild.roles[R] for R in roles]
        self.mention, self.display_name = f"<@{id}>", f"user{id}"
        self.premium_since = object() if booster else None

        class Avatar:
            def replace(self, **kw):
                return self

            async def read(self):
                B = io.BytesIO()
                Image.new("RGB", (64, 64), (200, 20, 20)).save(B, "PNG")
                return B.getvalue()
        self.display_avatar = Avatar()

    async def add_roles(self, *roles, reason=None):
        self.roles += [R for R in roles if R not in self.roles]

    async def remove_roles(self, *roles, reason=None):
        self.roles = [R for R in self.roles if R not in roles]


class Role:
    def __init__(self, id):
        self.id, self.mention, self.position = id, f"<@&{id}>", id


@pytest.fixture
def X(monkeypatch):
    import cogs.Modules.Growth.karma as kc
    import cogs.Modules.Growth.weekly as wc
    from tests.economy.fakes import DB

    D = DB()
    monkeypatch.setattr(kc, "Db", lambda: D)
    monkeypatch.setattr(wc, "Db", lambda: D)
    Config = {"karma": dict(K.SETTINGS), "levels": {**LEVELS, "roles": [{"role": 101, "xp": 5000}], "utc_offset": -5},
              "weekly": {**W.SETTINGS, "enabled": True, "channel": 9, "role": 300, "prizes": [
                  {"roles": [301, 302, 303], "coins": 5000, "x": 1.2}, {"role": 304, "coins": 3000, "x": 1.0}, {"role": None, "coins": 0, "x": 1.0}]}}

    class Store:
        async def Get(self, guild_id):
            return Config

        async def Set(self, guild_id, section, changes):
            Config[section] = {**Config[section], **changes}
    monkeypatch.setattr(kc, "Store", Store)
    monkeypatch.setattr(wc, "Store", Store)
    Guild = N(id=1, name="Sótano", roles={I: Role(I) for I in (101, 300, 301, 302, 303, 304, 3)}, members={})
    Guild.get_role = lambda i: Guild.roles.get(i)
    Guild.get_member = lambda i: Guild.members.get(i)
    Guild.premium_subscriber_role = Guild.roles[3]
    Posted = []

    class Channel:
        async def send(self, content=None, embed=None, file=None, **kw):
            Posted.append((content, embed, file))
    Guild.get_channel = lambda i: Channel() if i == 9 else None
    return N(kc=kc, wc=wc, D=D, Config=Config, Guild=Guild, Posted=Posted)


def run(c):
    return asyncio.run(c)


def Interaction(guild, user):
    Said = []

    async def Send(content=None, embed=None, **kw):
        Said.append(content if not embed else (embed.description or "") + " | " + (embed.footer.text or ""))
    return N(guild=guild, user=user, response=N(send_message=Send)), Said


def test_giving_karma(X, monkeypatch):
    from core import vip

    monkeypatch.setattr(vip, "MemberTier", lambda m: None)
    Cog = X.kc.Karma.__new__(X.kc.Karma)
    Cog.locks = {}
    Ana, Luis, Eva = Member(5, X.Guild), Member(6, X.Guild), Member(7, X.Guild)
    I, Said = Interaction(X.Guild, Ana)
    Dar = X.kc.Karma.dar.callback
    run(Dar(Cog, I, Luis, None))
    assert "necesitas el rol" in Said[-1]  # no Visitante yet (no points)
    run(X.D["levels"].insert_one({"_id": "1:5", "xp": 20000}))  # Asentado: no longer wears Visitante, but has its points
    run(Dar(Cog, I, Luis, "por ayudarme <@99>"))
    assert "le dio karma" in Said[-1] and "por ayudarme" in Said[-1] and "<@99>" not in Said[-1] and "te quedan 2" in Said[-1]
    run(Dar(Cog, I, Luis, None))
    assert "Hoy ya le diste" in Said[-1]  # 1 a day to the same person
    run(Dar(Cog, I, Ana, None))
    assert "no cuenta" in Said[-1]
    for Who in (Eva, Member(8, X.Guild)):
        run(Dar(Cog, I, Who, None))
    run(Dar(Cog, I, Member(10, X.Guild), None))
    assert "Ya diste tus **3**" in Said[-1]  # the daily limit
    Ana.roles.append(X.Guild.roles[3])  # boosting: 5 a day
    run(Dar(Cog, I, Member(10, X.Guild), None))
    assert "le dio karma" in Said[-1]
    assert run(X.kc.Total(1, 6)) == 1 and run(X.kc.Total(1, 7)) == 1


def test_taking_karma(X, monkeypatch):
    from core import vip

    Tier = {"t": None}
    monkeypatch.setattr(vip, "MemberTier", lambda m: Tier["t"])
    Cog = X.kc.Karma.__new__(X.kc.Karma)
    Cog.locks = {}
    Ana = Member(5, X.Guild)
    run(X.D["levels"].insert_one({"_id": "1:5", "xp": 6000}))
    Others = [Member(I, X.Guild) for I in range(20, 27)]
    for M in Others:
        run(X.D["profile_cards"].insert_one({"_id": f"1:{M.id}", "guild_id": 1, "user_id": M.id, "karma": 2}))
    I, Said = Interaction(X.Guild, Ana)
    Dar, Quitar = X.kc.Karma.dar.callback, X.kc.Karma.quitar.callback
    run(Dar(Cog, I, Others[0], None))  # giving doesn't use up taking
    run(Quitar(Cog, I, Others[0], "spam"))
    assert "le quitó karma" in Said[-1] and "te quedan 2 para quitar" in Said[-1] and run(X.kc.Total(1, 20)) == 2
    run(Quitar(Cog, I, Others[0], None))
    assert "Hoy ya le quitaste" in Said[-1]  # 1 a day to the same person
    Empty = Member(30, X.Guild)
    run(Quitar(Cog, I, Empty, None))
    assert "no tiene karma" in Said[-1] and run(X.kc.Total(1, 30)) == 0  # never below 0, and the try isn't spent
    for M in Others[1:3]:
        run(Quitar(Cog, I, M, None))
    run(Quitar(Cog, I, Others[3], None))
    assert "Ya quitaste tus **3**" in Said[-1]
    Ana.roles.append(X.Guild.roles[3])  # boosting doesn't give more to take
    run(Quitar(Cog, I, Others[3], None))
    assert "Ya quitaste tus **3**" in Said[-1]
    Tier["t"] = "icono"  # VIP: 5
    run(Quitar(Cog, I, Others[3], None))
    assert "le quitó karma" in Said[-1] and "te quedan 1" in Said[-1]
    run(Dar(Cog, I, Others[4], None))  # and giving still works
    assert "le dio karma" in Said[-1]


def test_closing_the_week(X, monkeypatch):
    import core.bot.Module as Module
    import core.economy.service as Service

    Paid = []

    class Eco:
        async def Add(self, guild_id, user_id, amount, reason, **kw):
            Paid.append((user_id, amount))

    async def On(g, m):
        return True
    monkeypatch.setattr(Service, "Economy", lambda: Eco())
    monkeypatch.setattr(Module, "ModuleCheck", On)
    G = X.Guild
    for I in range(4):
        G.members[20 + I] = Member(20 + I, G)
    Old = G.members[30] = Member(30, G, (300, 301, 304))  # last week's winner
    X.Config["weekly"]["winners"] = [30]
    Close = W.NextClose(T, X.Config["weekly"], -5)
    X.Config["weekly"]["next_close"] = Close
    Week = W.WeekId(Close)
    for User, Xp in ((20, 900), (21, 1500), (22, 700), (23, 100), (99, 5000)):  # 99 left the server
        run(X.D[W.WEEK].insert_one({"guild_id": 1, "week": Week, "user_id": User, "xp": Xp}))
    run(X.D[W.WEEK].insert_one({"guild_id": 1, "week": "2020-01-01T00:00", "user_id": 20, "xp": 1}))  # an old week
    Cog = X.wc.WeeklyTop.__new__(X.wc.WeeklyTop)
    Cog.locks = {}
    Note = run(Cog.Close(G, by=1))
    assert "3 ganadores" in Note
    S = X.Config["weekly"]
    assert S["winners"] == [21, 20, 22] and S["bonus"] == {"21": 1.2} and S["next_close"] > Close
    assert {R.id for R in G.members[21].roles} == {300, 301, 302, 303} and {R.id for R in G.members[20].roles} == {300, 304}
    assert Old.roles == []  # last week's roles go
    assert Paid == [(21, 5000), (20, 3000)]
    Content, Embed, File = X.Posted[-1]
    assert "<@21>" in Content and File.filename == "podio.webp" and "`#1` <@21>" in Embed.description
    assert run(X.D[W.WEEK].count_documents({"week": "2020-01-01T00:00"})) == 0  # old weeks are cleaned up
    assert run(Cog.Close(G)) == "La semana todavía no ha terminado."


def test_symbols_no_font_has_are_skipped():
    from core import rank_card as R

    assert R.Runs("꒰ Sótano ꒱ ♡", R.Font(30)) == [("text", " Sótano  ♡")]


def test_the_podium_uses_the_custom_image(X):
    from core import rank_card as R

    Red = io.BytesIO()
    Image.new("RGB", (2000, 1000), (220, 0, 0)).save(Red, "PNG")
    run(X.D[X.wc.ASSETS].insert_one({"_id": 1, "image": R.PrepareUpload(Red.getvalue(), (1500, 780))}))
    G = X.Guild
    Ana = G.members[5] = Member(5, G)
    File = run(X.wc.PodiumFile(G, [(Ana, 100)], X.Config["weekly"], T, -5))
    Picture = Image.open(File.fp).convert("RGB")
    assert Picture.size == (1500, 780) and Picture.getpixel((60, 400))[0] > Picture.getpixel((60, 400))[2] + 40  # reddish background
