import asyncio
import random
from collections import Counter
from datetime import timedelta
from types import SimpleNamespace as N

import pytest

from core import giveaways as G


def test_duration_eligibility_weights():
    assert G.ParseDuration("1d 2h 30m") == timedelta(days=1, hours=2, minutes=30)
    assert G.ParseDuration("90m") == timedelta(minutes=90) and G.ParseDuration("3 días") == timedelta(days=3)
    for Bad in ("mañana", "30s", "61d", "5 lunas"):
        with pytest.raises(ValueError):
            G.ParseDuration(Bad)
    assert G.Eligible({1, 2}, [1, 2], [3]) == (True, "")
    assert not G.Eligible({1}, [1, 2], [])[0] and not G.Eligible({1, 2, 3}, [1], [3])[0]
    Bonuses = [{"role": 10, "x": 1.2}, {"role": 11, "x": 2.0}]
    assert G.Weight({10}, Bonuses) == (1.2, 10) and G.Weight({10, 11}, Bonuses) == (2.0, 11) and G.Weight({5}, Bonuses) == (1.0, None)
    assert G.ParseBonus("x1.2") == 1.2 and G.ParseBonus("2,5") == 2.5
    for Bad in ("1", "0.5", "11", "mucho"):
        with pytest.raises(ValueError):
            G.ParseBonus(Bad)


def test_the_draw_is_fair_and_never_repeats():
    Rng = random.Random(7)
    assert sorted(G.Draw([(1, 1), (2, 1), (3, 1)], 3, Rng)) == [1, 2, 3]
    assert len(G.Draw([(1, 1), (2, 1)], 5, Rng)) == 2  # fewer people than winners
    assert G.Draw([], 3, Rng) == []
    Wins = Counter(G.Draw([(1, 1.0), (2, 2.0)], 1, Rng)[0] for _ in range(6000))
    assert 1.8 < Wins[2] / Wins[1] < 2.2  # x2 wins about twice as often
    assert G.Chance(2, 10, 1) == 0.2 and G.Chance(5, 5, 3) == 1.0


# ---------------- the cog ----------------


class Role:
    def __init__(self, id):
        self.id = id


class Member:
    def __init__(self, id, roles=()):
        self.id, self.roles = id, [Role(R) for R in roles]
        self.dms, self.mention = [], f"<@{id}>"

    async def send(self, embed=None, **kw):
        self.dms.append(embed.title)

    async def add_roles(self, *roles, reason=None):
        self.roles += [R for R in roles if R not in self.roles]

    async def remove_roles(self, *roles, reason=None):
        self.roles = [R for R in self.roles if R not in roles]


class Interaction:
    def __init__(self, guild, user):
        self.guild, self.user, self.said = guild, user, []
        Self = self

        class Response:
            done = False

            async def defer(self, **kw):
                Response.done = True

            async def send_message(self, text=None, **kw):
                Self.said.append(text)

            async def edit_message(self, content=None, **kw):
                Self.said.append(content)

            def is_done(self):
                return Response.done

        class Followup:
            async def send(self, text=None, **kw):
                Self.said.append(text)
        self.response, self.followup = Response(), Followup()


@pytest.fixture
def X(monkeypatch):
    import cogs.Modules.Growth.giveaways as gc
    import core.economy.service as Service
    from tests.economy.fakes import DB

    D = DB()
    monkeypatch.setattr(gc, "Db", lambda: D)
    Balances, Sent, Edits = {}, [], []

    class Eco:
        async def Remove(self, guild_id, user_id, amount, reason, **kw):
            if Balances.get(user_id, 0) < amount:
                raise Service.InsufficientFunds("no")
            Balances[user_id] -= amount

        async def Add(self, guild_id, user_id, amount, reason, **kw):
            Balances[user_id] = Balances.get(user_id, 0) + amount
    monkeypatch.setattr(Service, "Economy", lambda: Eco())

    async def EditRaw(http, channel_id, message_id, components):
        Edits.append(components)
    monkeypatch.setattr(gc, "EditRaw", EditRaw)

    class Channel:
        id = 9

        def get_partial_message(self, i):
            return N(id=i)

        async def send(self, text, **kw):
            Sent.append((text, kw.get("allowed_mentions")))
    Members = {}
    Guild = N(id=1, name="Sótano", get_member=lambda i: Members.get(i), get_channel=lambda i: Channel() if i == 9 else None, get_role=lambda i: None)
    Cog = gc.Giveaways.__new__(gc.Giveaways)
    Cog.client = N(get_guild=lambda i: Guild, http=None)
    Cog.pending, Cog.locks = {}, {}
    Cog.UpdateSoon = lambda gw: None
    Gw = {"_id": "ABCD1234", "guild_id": 1, "channel_id": 9, "message_id": 55, "host": 7, "prize": "Nitro", "description": "",
          "winners_count": 1, "cost": 100, "required": [1], "blocked": [3], "bonuses": [{"role": 2, "x": 2.0}], "json": None,
          "banner": "", "color": "#BBA896", "ping": None, "phrase": "x", "status": "active", "ends_at": G.Now() + timedelta(hours=1),
          "created_at": G.Now(), "winners": [], "rerolled": []}
    asyncio.run(D[G.GIVEAWAYS].insert_one(Gw))
    return N(gc=gc, D=D, Cog=Cog, Guild=Guild, Members=Members, Balances=Balances, Sent=Sent, Edits=Edits)


def run(c):
    return asyncio.run(c)


def test_joining_with_fee_requirements_and_leaving(X):
    Ana = X.Members[10] = Member(10, [1, 2])
    Poor = X.Members[11] = Member(11, [1])
    Banned = X.Members[12] = Member(12, [1, 3])
    NoRole = X.Members[13] = Member(13, [])
    X.Balances.update({10: 500, 11: 50})
    I = Interaction(X.Guild, Ana)
    run(X.Cog.Join(I, "ABCD1234"))
    assert "Estás dentro" in I.said[-1] and "x2" in I.said[-1] and X.Balances[10] == 400
    run(X.Cog.Join(I, "ABCD1234"))  # again: asks if they want to leave, no second charge
    assert "Ya estás dentro" in I.said[-1] and X.Balances[10] == 400
    for Who, Expect in ((Poor, "No te alcanza"), (Banned, "no puedes participar"), (NoRole, "Te falta")):
        J = Interaction(X.Guild, Who)
        run(X.Cog.Join(J, "ABCD1234"))
        assert Expect in J.said[-1]
    assert X.Balances[11] == 50 and run(X.gc.Participants("ABCD1234")) == 1
    run(X.Cog.Leave(I, "ABCD1234"))
    assert "devolví" in I.said[-1] and X.Balances[10] == 500 and run(X.gc.Participants("ABCD1234")) == 0


def test_ending_rerolling_and_cancelling(X):
    People = [Member(20 + K, [1]) for K in range(4)]
    for P in People:
        X.Members[P.id] = P
        X.Balances[P.id] = 100
        run(X.Cog.Join(Interaction(X.Guild, P), "ABCD1234"))
    del X.Members[23]  # left the server: can't win
    X.Members[22].roles.append(Role(3))  # now blocked: can't win
    Note = run(X.Cog.End("ABCD1234", by=7))
    Gw = run(X.D[G.GIVEAWAYS].find_one({"_id": "ABCD1234"}))
    assert Gw["status"] == "ended" and len(Gw["winners"]) == 1 and Gw["winners"][0] in (20, 21) and "4 participantes" in Note
    Winner = Gw["winners"][0]
    assert f"<@{Winner}>" in X.Sent[-1][0] and X.Members[Winner].dms == ["Ganaste un sorteo"]
    assert run(X.Cog.End("ABCD1234")) == "Ese sorteo ya no está en curso."  # never twice
    assert X.Edits and any(B.get("label") == "Terminado" for B in X.Edits[-1][0]["components"][-1]["components"])

    I = Interaction(X.Guild, N(id=7, guild_permissions=N(administrator=True, manage_guild=True, manage_events=True)))
    run(X.gc.Giveaways.repetir.callback(X.Cog, I, "ABCD1234", 1))
    Gw = run(X.D[G.GIVEAWAYS].find_one({"_id": "ABCD1234"}))
    assert Gw["winners"] == [41 - Winner] and Gw["rerolled"] == [Winner]  # the other valid person
    run(X.gc.Giveaways.repetir.callback(X.Cog, I, "ABCD1234", 1))
    assert "No queda nadie" in I.said[-1]


def test_cancelling_refunds_everyone_once(X):
    for K in range(3):
        P = X.Members[30 + K] = Member(30 + K, [1])
        X.Balances[P.id] = 100
        run(X.Cog.Join(Interaction(X.Guild, P), "ABCD1234"))
    assert all(X.Balances[30 + K] == 0 for K in range(3))
    I = Interaction(X.Guild, N(id=7, guild_permissions=N(administrator=True, manage_guild=True, manage_events=True)))
    run(X.gc.Giveaways.cancelar.callback(X.Cog, I, "ABCD1234"))
    assert "a 3 personas" in I.said[-1] and all(X.Balances[30 + K] == 100 for K in range(3))
    run(X.gc.Giveaways.cancelar.callback(X.Cog, I, "ABCD1234"))  # again: nothing
    assert "no está en curso" in I.said[-1] and all(X.Balances[30 + K] == 100 for K in range(3))


def test_account_and_server_age():
    Now = G.Now()
    Gw = {"min_account_days": 30, "min_member_days": 7}
    assert G.AgeOk(Now - timedelta(days=40), Now - timedelta(days=8), Now, Gw) == (True, "")
    assert "cuenta" in G.AgeOk(Now - timedelta(days=5), Now - timedelta(days=8), Now, Gw)[1]
    assert "servidor" in G.AgeOk(Now - timedelta(days=40), Now - timedelta(days=2), Now, Gw)[1]
    assert G.AgeOk(None, None, Now, {})[0]  # no minimums
    assert G.ExpiredClaims({"5": Now - timedelta(minutes=1), "6": Now + timedelta(hours=1)}, Now) == [5]
    assert G.AutoPrizeText({"auto_coins": 500, "auto_role": 7, "auto_role_days": 3}) == "500 monedas · <@&7> durante 3 días"


def test_young_accounts_cant_join(X):
    run(X.D[G.GIVEAWAYS].update_one({"_id": "ABCD1234"}, {"$set": {"min_account_days": 30, "cost": 0}}))
    Young = X.Members[40] = Member(40, [1])
    Young.created_at = G.Now() - timedelta(days=3)
    I = Interaction(X.Guild, Young)
    run(X.Cog.Join(I, "ABCD1234"))
    assert "30" in I.said[-1] and run(X.gc.Participants("ABCD1234")) == 0


def test_claiming_automatic_prizes_and_rerolling_late_winners(X, monkeypatch):
    run(X.D[G.GIVEAWAYS].update_one({"_id": "ABCD1234"}, {"$set": {"cost": 0, "claim_hours": 24, "auto_coins": 700,
                                                                  "auto_role": 77, "auto_role_days": 2, "winners_count": 1}}))
    Prize = Role(77)
    X.Guild.get_role = lambda i: Prize if i == 77 else None
    for K in range(3):
        P = X.Members[50 + K] = Member(50 + K, [1])
        run(X.Cog.Join(Interaction(X.Guild, P), "ABCD1234"))
    run(X.Cog.End("ABCD1234", by=7))
    Gw = run(X.D[G.GIVEAWAYS].find_one({"_id": "ABCD1234"}))
    First = Gw["winners"][0]
    assert list(Gw["pending_claims"]) == [str(First)] and not X.Balances.get(First)  # nothing until they claim
    Other = next(U for U in (50, 51, 52) if U != First)
    I = Interaction(X.Guild, X.Members[Other])
    run(X.Cog.Claim(I, "ABCD1234"))
    assert "para quien ganó" in I.said[-1]
    # They don't claim in time: someone else is drawn
    run(X.D[G.GIVEAWAYS].update_one({"_id": "ABCD1234"}, {"$set": {f"pending_claims.{First}": G.Now() - timedelta(minutes=1)}}))
    run(X.Cog.Expire())
    Gw = run(X.D[G.GIVEAWAYS].find_one({"_id": "ABCD1234"}))
    Second = Gw["winners"][0]
    assert Second != First and Gw["expired"] == [First] and list(Gw["pending_claims"]) == [str(Second)]
    I = Interaction(X.Guild, X.Members[Second])
    run(X.Cog.Claim(I, "ABCD1234"))
    assert "Reclamado" in I.said[-1] and X.Balances[Second] == 700 and Prize in [R for R in X.Members[Second].roles]
    run(X.Cog.Claim(I, "ABCD1234"))
    assert "Ya reclamaste" in I.said[-1] and X.Balances[Second] == 700  # never twice
    # The role was for 2 days
    run(X.D[X.gc.TEMP_ROLES].update_many({}, {"$set": {"until": G.Now() - timedelta(seconds=1)}}))
    run(X.Cog.TempRoles())
    assert Prize not in X.Members[Second].roles and run(X.D[X.gc.TEMP_ROLES].count_documents({})) == 0


def test_without_a_deadline_prizes_go_out_at_once(X):
    run(X.D[G.GIVEAWAYS].update_one({"_id": "ABCD1234"}, {"$set": {"cost": 0, "auto_coins": 300, "winners_count": 1}}))
    P = X.Members[60] = Member(60, [1])
    run(X.Cog.Join(Interaction(X.Guild, P), "ABCD1234"))
    run(X.Cog.End("ABCD1234", by=7))
    assert X.Balances[60] == 300


def test_codes_for_the_winners():
    assert G.ParseSecrets("  A-1 \n\n B-2 ") == ["A-1", "B-2"] and G.ParseSecrets(None) == []
    with pytest.raises(ValueError):
        G.ParseSecrets("\n".join(str(K) for K in range(G.SECRETS_MAX + 1)))
    with pytest.raises(ValueError):
        G.ParseSecrets("x" * (G.SECRET_MAX + 1))
    assert G.NextSecret(["ALL"], {"5": "ALL"}, 6) == "ALL"  # one code: everybody gets it
    assert G.NextSecret(["A", "B"], {"5": "A"}, 6) == "B" and G.NextSecret(["A", "B"], {"5": "A", "6": "B"}, 7) is None
    assert G.NextSecret(["A", "B"], {"5": "A"}, 5) is None  # never twice to the same person
    Text = G.AutoPrizeText({"secret_prizes": ["SECRET-CODE"]})
    assert "MD" in Text and "SECRET" not in Text  # the code itself is never shown


def test_codes_and_hand_prizes_go_to_the_winners(X):
    run(X.D[G.GIVEAWAYS].update_one({"_id": "ABCD1234"}, {"$set": {"cost": 0, "winners_count": 2, "secret_prizes": ["AAA", "BBB"],
                                                                  "manual_prize": "Un dibujo", "required": [], "blocked": [], "bonuses": []}}))
    Got = {}
    for K in (60, 61):
        P = X.Members[K] = Member(K)

        async def Send(embed=None, P=P, **kw):
            Got.setdefault(P.id, []).append(embed.description if embed else kw)
        P.send = Send
        run(X.Cog.Join(Interaction(X.Guild, P), "ABCD1234"))
    Host = X.Members[7] = Member(7)
    run(X.Cog.End("ABCD1234", by=7))
    Gw = run(X.D[G.GIVEAWAYS].find_one({"_id": "ABCD1234"}))
    assert sorted(Gw["secret_given"].values()) == ["AAA", "BBB"]
    for K in (60, 61):
        assert any("Un dibujo" in D and "<@7>" in D for D in Got[K])  # who hands it over
        assert any(f"||{Gw['secret_given'][str(K)]}||" in D for D in Got[K])  # their own code, as a spoiler
    assert all("AAA" not in T and "BBB" not in T for T, _ in X.Sent)  # never in the channel
    run(X.Cog.SendSecret(X.Guild, "ABCD1234", 60))  # again: nothing new
    assert len([D for D in Got[60] if "||" in D]) == 1
    X.Members[62] = Member(62)
    run(X.Cog.SendSecret(X.Guild, "ABCD1234", 62))  # none left: the host is told
    assert Host.dms


def test_removing_a_bonus_with_one():
    import cogs.Modules.Growth.giveaways as gc

    Builder = N(d={"bonuses": [{"role": 2, "x": 2.0}, {"role": 3, "x": 1.5}]}, Refresh=None)
    Notes = []

    async def Refresh(interaction, note=None):
        Notes.append(note)
    Builder.Refresh = Refresh
    M = gc.BonusModal.__new__(gc.BonusModal)
    M.b, M.role, M.x = Builder, N(values=[N(id=2, mention="<@&2>")]), N(value="1")
    run(M.on_submit(N()))
    assert Builder.d["bonuses"] == [{"role": 3, "x": 1.5}] and "Sin bonus" in Notes[-1]


def test_one_of_the_required_roles_is_enough():
    assert G.Eligible({2}, [1, 2], [], any_=True) == (True, "")
    Ok, Why = G.Eligible({3}, [1, 2], [], any_=True)
    assert not Ok and "<@&1> o <@&2>" in Why
    # a blocked role still keeps you out
    assert not G.Eligible({2, 9}, [1, 2], [9], any_=True)[0]
    # with no required roles, anyone can join
    assert G.Eligible(set(), [], [], any_=True)[0]
    assert G.Required({"required": [1, 2], "required_any": True}) == "uno de <@&1> o <@&2>"
    assert G.Required({"required": [1, 2]}) == "<@&1>, <@&2>"


def test_the_host_cant_join_or_win_their_own(X):
    Host = X.Members[7] = Member(7, [1])
    I = Interaction(X.Guild, Host)
    run(X.Cog.Join(I, "ABCD1234"))
    assert "organiza" in I.said[-1] and run(X.gc.Participants("ABCD1234")) == 0
    # an entry from before the fix still can't win
    run(X.D[G.ENTRIES].insert_one({"_id": "ABCD1234:7", "giveaway": "ABCD1234", "guild_id": 1, "user_id": 7, "at": G.Now(), "paid": 0}))
    Gw = run(X.D[G.GIVEAWAYS].find_one({"_id": "ABCD1234"}))
    assert run(X.Cog.Pool(X.Guild, Gw, set())) == []
