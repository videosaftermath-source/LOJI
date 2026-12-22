import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as N

import discord
import pytest

from core import applications as A


def test_rules():
    assert A.FreeSlots(6, 8) == 2 and A.FreeSlots(9, 8) == 0
    assert A.IsReviewer({1, 2}, {"reviewers": [2]}) and not A.IsReviewer({1}, {"reviewers": [2]})
    assert A.RolesAsNames("un <@&5> o <@&6>", {5: "Mod"}) == "un **@Mod** o **@rol**"
    assert A.Duration(0.5) == "menos de un día" and A.Duration(10) == "10 días" and A.Duration(400) == "13 meses"
    assert A.CleanAnswer(["  hola ", "", "adiós"]) == "hola\nadiós"
    assert "<@&1397259500125425675>" in A.WELCOME and len(A.WELCOME) <= 2000
    assert A.Defaults(1277841018825478164)["slots"] == 8 and A.Defaults(1)["reviewers"] == []
    assert A.TicketKey("AbCdEf1234") == "AbCdEf1234" and type(A.TicketKey("6763f0c2a1b2c3d4e5f60718")).__name__ == "ObjectId"
    # Slots count like the staff list: a moderator who still wears helper isn't a helper
    Helper, Mod, Other = N(id=1, position=5), N(id=2, position=9), N(id=3, position=20)
    People = [N(roles=[Helper]), N(roles=[Helper, Mod]), N(roles=[Helper, Other]), N(roles=[Mod])]
    assert A.RankHolders(People, {1, 2}, 1) == [People[0], People[2]]  # Other isn't a staff rank: still a helper


def test_the_button_works_with_ticket_ids():
    from cogs.Modules.applications import AppButton

    assert AppButton("send", "AbCdEf1234").item.custom_id == "app:send:AbCdEf1234"  # it used to fail: ids aren't ObjectIds


class Role:
    def __init__(self, id, name="r"):
        self.id, self.name, self.members, self.managed = id, name, [], False
        self.mention = f"<@&{id}>"


class Member:
    def __init__(self, id, guild, roles=()):
        self.id, self.guild, self.name, self.display_name = id, guild, f"u{id}", f"U{id}"
        self.mention = f"<@{id}>"
        self.roles = [guild.map[R] for R in roles]
        self.display_avatar = None
        self.joined_at = datetime.now(timezone.utc) - timedelta(days=40)
        self.created_at = datetime.now(timezone.utc) - timedelta(days=900)
        self.dms = []

    async def add_roles(self, *roles, reason=None):
        for R in roles:
            self.roles.append(R)
            R.members.append(self)

    async def send(self, text=None, **kw):
        self.dms.append(text)


@pytest.fixture
def X(monkeypatch):
    import cogs.Modules.applications as ac
    from core import weekly as W
    from core.levels import SETTINGS as LEVELS
    from tests.economy.fakes import DB

    D = DB()
    monkeypatch.setattr(ac, "Db", lambda: D)
    Config = {"applications": {**A.SETTINGS, "enabled": True, "panel": "Postulación", "review_channel": 77, "slot_role": 10, "slots": 2,
                               "roles": [10, 11], "reviewers": [90]},
              "weekly": {**W.SETTINGS}, "levels": {**LEVELS}}

    class Store:
        async def Get(self, guild_id):
            return Config

        async def Set(self, guild_id, section, changes):
            Config[section] = {**Config[section], **changes}
    monkeypatch.setattr(ac, "Store", Store)
    Map = {I: Role(I, f"rol{I}") for I in (10, 11, 90)}
    Guild = N(id=5, name="Sótano", roles=list(Map.values()), map=Map)
    Guild.get_role = lambda i: Map.get(i)
    Guild.members = {}
    Guild.get_member = lambda i: Guild.members.get(i)
    Review = N(id=77, sent=[])

    async def ReviewSend(embed=None, view=None, **kw):
        Review.sent.append((embed, view))
        return N(id=500)
    Review.send = ReviewSend
    Ticket = N(id=300, sent=[], history_msgs=[], name="postulacion-001")

    async def TicketSend(text=None, **kw):
        Ticket.sent.append(text)
    Ticket.send = TicketSend

    def History(**kw):
        async def gen():
            for M in Ticket.history_msgs:
                yield M
        return gen()
    Ticket.history = History
    Guild.get_channel = lambda i: {77: Review, 300: Ticket}.get(i)
    Events = []
    Client = N(dispatch=lambda *a: Events.append(a), guilds=[Guild])
    Cog = ac.Applications.__new__(ac.Applications)
    Cog.client, Cog.locks = Client, {}
    return N(ac=ac, D=D, Config=Config, G=Guild, Review=Review, Ticket=Ticket, Events=Events, Cog=Cog)


def run(c):
    return asyncio.run(c)


def Inter(guild, user, channel=None, message=None):
    Said = []

    class Response:
        done = False

        async def send_message(self, text=None, **kw):
            Said.append(text)

        async def edit_message(self, **kw):
            pass

        async def defer(self, **kw):
            pass

        async def send_modal(self, modal):
            Said.append(modal)

    async def Follow(text=None, **kw):
        Said.append(text)
    return N(guild=guild, user=user, channel=channel, message=message, response=Response(), followup=N(send=Follow)), Said


def test_the_whole_application(X):
    G, D = X.G, X.D
    Ana = Member(1, G)
    Boss = Member(2, G, [90])
    G.members = {1: Ana, 2: Boss}
    Tid = run(D["Tickets"].insert_one({"_id": "AbCdEf1234", "GuildID": 5, "UserID": 1, "panel": "Postulación", "ChannelID": 300, "closed": None,
                                        "application": {"state": "open", "intro": 1}})).inserted_id
    run(D["infractions"].insert_one({"guild_id": 5, "staff": 1, "action": "Warning", "reason": "inactividad", "timestamp": datetime.now(timezone.utc)}))
    run(D[A.NOTES].insert_one({"guild_id": 5, "user_id": 1, "author": 2, "text": "Se retiró por estudios, buena actitud", "at": datetime.now(timezone.utc)}))
    I, Said = Inter(G, Ana, X.Ticket)
    run(X.Cog.Press(I, "send", Tid))
    assert "Primero responde" in Said[-1]  # nothing written yet
    X.Ticket.history_msgs = [N(author=Ana, content="Tengo 19 años", attachments=[]), N(author=Boss, content="hola", attachments=[]),
                             N(author=Ana, content="Quiero ayudar", attachments=[])]
    run(X.Cog.Press(I, "send", Tid))
    assert "solicitud ha sido recibida" in Said[-1]
    Embed, View = X.Review.sent[-1]
    Text = " ".join(F.value for F in Embed.fields)
    assert "Tengo 19 años\nQuiero ayudar" in Text and "hola" not in Text.split("Respuestas")[0]
    assert "Sí, ya fue staff" in Text and "Warning" in Text and "estudios" in Text  # sanctions and notes
    run(X.Cog.Press(I, "send", Tid))
    assert "ya fue enviada" in Said[-1]
    Ticket = run(D["Tickets"].find_one({"_id": Tid}))
    assert Ticket["application"]["state"] == "review"
    # Ana can't approve herself; the Consejo can
    I2, Said2 = Inter(G, Ana)
    run(X.Cog.Press(I2, "ok", Tid))
    assert "Consejo Supremo" in Said2[-1]
    I3, Said3 = Inter(G, Boss)
    run(X.Cog.Press(I3, "ok", Tid))
    assert {R.id for R in Ana.roles} == {10, 11} and "**@rol" in Ana.dms[-1] and "Sótano" in Ana.dms[-1]
    assert X.Events[-1][0] == "pticket_close" and X.Events[-1][2] == "Postulación aprobada"
    run(X.Cog.Press(I3, "no", Tid))
    assert "ya se decidió" in Said3[-1]


def test_full_slots_waiting_list_and_rejection(X):
    G, D = X.G, X.D
    Ana, Leo, Boss = Member(1, G), Member(3, G), Member(2, G, [90])
    G.members = {1: Ana, 2: Boss, 3: Leo}
    for I_ in (20, 21):
        X.G.map[10].members.append(Member(I_, G))  # 2/2 helpers
    Tid = run(D["Tickets"].insert_one({"GuildID": 5, "UserID": 1, "panel": "Postulación", "ChannelID": 300, "closed": None,
                                        "application": {"state": "open"}})).inserted_id
    X.Ticket.history_msgs = [N(author=Ana, content="Hola, me postulo", attachments=[])]
    I, Said = Inter(G, Ana, X.Ticket)
    run(X.Cog.Press(I, "send", Tid))
    assert "llenos" in Said[-1] and not X.Review.sent
    run(X.Cog.Press(I, "wait", Tid))
    assert run(D[A.WAITLIST].count_documents({"user_id": 1})) == 1 and X.Events[-1][0] == "pticket_close"
    assert run(X.Cog.CheckWaitlist(G)) == 0  # still full
    X.G.map[10].members.pop()
    assert run(X.Cog.CheckWaitlist(G)) == 1 and "Se liberó un cupo" in Ana.dms[-1]
    assert run(X.Cog.CheckWaitlist(G)) == 0  # told once
    # A rejection: DM with the reason and the ticket closes
    Tid2 = run(D["Tickets"].insert_one({"GuildID": 5, "UserID": 3, "panel": "Postulación", "ChannelID": 300, "closed": None,
                                         "application": {"state": "review"}})).inserted_id
    I2, Said2 = Inter(G, Boss)
    run(X.Cog.Reject(I2, Tid2, "Poca actividad"))
    assert "no fue aceptada" in Leo.dms[-1] and "Poca actividad" in Leo.dms[-1] and X.Events[-1][2] == "Postulación rechazada"


def test_staff_notes_only_for_reviewers(X):
    G = X.G
    Ana, Boss = Member(1, G), Member(2, G, [90])
    I, Said = Inter(G, Ana)
    run(X.ac.Applications.note_staff.callback(X.Cog, I, Boss, "nota"))
    assert "Solo el **Consejo Supremo**" in Said[-1]
    I2, Said2 = Inter(G, Boss)
    run(X.ac.Applications.note_staff.callback(X.Cog, I2, Ana, "Se retiró en buenos términos"))
    assert "1 en total" in Said2[-1]
    run(X.ac.Applications.note_borrar.callback(X.Cog, I2, Ana, 1))
    assert run(X.D[A.NOTES].count_documents({})) == 0


def test_the_sotano_form_is_the_default():
    import json

    Intro = json.loads(A.Defaults(1277841018825478164)["intro"])
    E = discord.Embed.from_dict(Intro["embeds"][0])
    assert "FORMULARIO" in E.title or "𝐹𝑂𝑅𝑀𝑈𝐿𝐴𝑅𝐼𝑂" in E.title
    assert not E.description.startswith("**") and "Enviar postulación" in E.description and len(E.description) <= 4096
