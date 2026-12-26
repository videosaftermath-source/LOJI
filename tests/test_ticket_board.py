from datetime import datetime, timedelta, timezone

from core import ticket_board as B

NOW = datetime(2026, 12, 26, 3, 0, tzinfo=timezone.utc)


def T(ch, opened_min, claimer=None, pending_min=None, staff_min=None, paused=False, panel="Reporte", resp=None, claimed_min=None):
    Afk = {}
    if pending_min is not None:
        Afk["pending_since"] = NOW - timedelta(minutes=pending_min)
    if staff_min is not None:
        Afk["staff_last"] = NOW - timedelta(minutes=staff_min)
    return {"ChannelID": ch, "UserID": 100 + ch, "panel": panel, "opened": (NOW - timedelta(minutes=opened_min)).timestamp(),
            "claimed": {"claimer": claimer, "claimedAt": NOW - timedelta(minutes=claimed_min) if claimed_min is not None else None},
            "afk": Afk, "afk_off": paused, "responses": resp or {}}


def test_status_and_order():
    A = T(1, 30)                                   # unclaimed, 30 min
    Bq = T(2, 90)                                  # unclaimed, 90 min (waiting longer)
    C = T(3, 200, claimer=9, pending_min=20)       # user waiting on staff
    D = T(4, 300, claimer=9, staff_min=5)          # staff answered
    E = T(5, 10, claimer=8, paused=True)
    assert [B.Status(x) for x in (A, C, D, E)] == ["unclaimed", "staff", "user", "paused"]
    assert [x["ChannelID"] for x in B.Sort([E, D, A, C, Bq])] == [2, 1, 3, 4, 5]


def test_filters_and_line():
    Ts = [T(1, 30), T(2, 40, claimer=9, pending_min=5), T(3, 50, claimer=7, staff_min=1, panel="Soporte")]
    assert [t["ChannelID"] for t in B.Filter(Ts, "sin_reclamar")] == [1]
    assert {t["ChannelID"] for t in B.Filter(Ts, "esperando")} == {1, 2}
    assert [t["ChannelID"] for t in B.Filter(Ts, "mios", 7)] == [3]
    assert [t["ChannelID"] for t in B.Filter(Ts, panel="sop")] == [3]
    L = B.Line(T(1, 30, resp={"Describe tu caso": "Para avisar de un acosador " * 10}))
    assert L.startswith("🔴 <#1> · Reporte · <@101> · abierto <t:") and "\n-# Para avisar" in L and L.endswith("…")


def test_summary():
    Open = [T(1, 30), T(2, 90), T(3, 200, claimer=9, pending_min=20, claimed_min=180), T(4, 300, claimer=9, staff_min=5)]
    Closed = [T(9, 600, claimer=8, claimed_min=590)]  # claimed 10 min after opening
    S = B.Summary(Open, Closed, NOW)
    assert S["total"] == 4 and S["by"] == {"unclaimed": 2, "staff": 1, "user": 1, "paused": 0}
    assert S["load"] == [(9, 2)] and S["oldest_unclaimed"] == NOW - timedelta(minutes=90)
    assert S["claims_counted"] == 2 and round(S["avg_claim_seconds"]) == 15 * 60  # (20 + 10) / 2 min
    Text = B.SummaryText(S)
    assert "**4** abiertos" in Text and "15 min" in Text and "<@9> 2" in Text
    assert B.SummaryText(B.Summary([], [], NOW)).startswith("✅")
    assert len(B.Pages([T(i, i) for i in range(1, 20)])) == 3 and B.Pages([]) == [[]]
    assert B.Duration(90 * 60) == "1 h 30 min" and B.Duration(26 * 3600) == "1 d 2 h"


def test_board_posts_once_then_edits_and_resends_if_deleted():
    import asyncio
    from types import SimpleNamespace as N

    import discord

    import cogs.Modules.ticketboard as tb
    from tests.economy.fakes import DB

    D = DB()
    Sent, Edited = [], []

    class Partial:
        def __init__(self, id):
            self.id = id

        async def edit(self, content=None, embed=None, attachments=None, allowed_mentions=None):
            if self.id not in Alive:
                raise discord.NotFound(N(status=404, reason="x"), "gone")
            assert embed is None and content is None and attachments[0].filename == "tickets.png"
            Edited.append((self.id, attachments[0].filename))

    class Channel(discord.TextChannel):
        def __init__(self):
            self.id = 50

        def get_partial_message(self, i):
            return Partial(i)

        async def send(self, embed=None, file=None, allowed_mentions=None):
            assert embed is None and file.filename == "tickets.png"
            Sent.append(file.fp.getvalue())
            Alive.add(900 + len(Sent))
            return N(id=900 + len(Sent))

    Alive = set()
    Ch = Channel()
    Guild = N(id=1, name="Sótano", get_member=lambda i: N(name=f"user{i}"), get_channel=lambda i: Ch if i == 50 else (N(id=i, name=f"reporte-{i}") if i in (10, 11) else None))
    asyncio.run(D["Tickets"].insert_many([
        {"_id": "a", "GuildID": 1, "ChannelID": 10, "UserID": 5, "panel": "Reporte", "opened": 1.0, "closed": None, "claimed": {"claimer": None}},
        {"_id": "b", "GuildID": 1, "ChannelID": 11, "UserID": 6, "panel": "Soporte", "opened": 2.0, "closed": None, "claimed": {"claimer": 7}, "afk": {"pending_since": NOW}},
        {"_id": "c", "GuildID": 1, "ChannelID": 12, "UserID": 6, "panel": "Soporte", "opened": 2.0, "closed": None, "claimed": {"claimer": 7}},  # channel gone
    ]))
    Cog = tb.TicketBoard.__new__(tb.TicketBoard)
    Cog.client = N(db=D)
    Doc = {"_id": 1, "channel": 50, "message": None}
    asyncio.run(D[tb.BOARDS].insert_one(Doc))
    assert asyncio.run(Cog.Post(Guild, Doc)) and len(Sent) == 1 and Sent[0][:4] == b"\x89PNG"
    Doc = asyncio.run(D[tb.BOARDS].find_one({"_id": 1}))
    assert Doc["message"] == 901
    asyncio.run(Cog.Post(Guild, Doc))
    assert len(Sent) == 1 and Edited and Edited[-1][0] == 901  # edited, not sent again
    Alive.clear()  # someone deleted the board
    asyncio.run(Cog.Post(Guild, Doc))
    assert len(Sent) == 2 and asyncio.run(D[tb.BOARDS].find_one({"_id": 1}))["message"] == 902


def test_default_channel_is_seeded_once_and_removal_sticks():
    import asyncio
    from types import SimpleNamespace as N

    import cogs.Modules.ticketboard as tb
    from tests.economy.fakes import DB

    D = DB()
    Cog = tb.TicketBoard.__new__(tb.TicketBoard)
    Cog.client = N(db=D)
    asyncio.run(Cog.Seed())
    Doc = asyncio.run(D[tb.BOARDS].find_one({"_id": 1277841018825478164}))
    assert Doc["channel"] == 1586251210460233789 and Doc["message"] is None
    asyncio.run(D[tb.BOARDS].update_one({"_id": 1277841018825478164}, {"$set": {"channel": None}}))  # removed with /ticket tablero
    asyncio.run(Cog.Seed())
    assert asyncio.run(D[tb.BOARDS].find_one({"_id": 1277841018825478164}))["channel"] is None


def test_only_support_and_reports():
    Ts = [T(1, 5, panel="Partner/Alianzas"), T(2, 5, panel="Postulación Crecimiento.Inc"), T(3, 5, panel="so"), T(4, 5, panel="Postulación Moderación"),
          T(5, 5, panel="VERIFICACION SELFIES"), T(6, 5, panel="Soporte General")]
    assert [t["ChannelID"] for t in B.Moderation(Ts)] == [3, 6]
    assert B.Kind("so") == "Reporte" and B.Kind("Soporte General") == "Soporte" and B.Kind("Postulación Moderación") is None


def test_terminal_draws_a_png():
    from core.ticket_terminal import Clean, Draw
    Png = Draw([{"status": "unclaimed", "channel": "reporte-1", "panel": "so", "user": "ʚ🌸ɞ lucy", "claimer": "", "since": NOW - timedelta(hours=2), "desc": "hola"}],
               B.Summary([T(1, 120)], [], NOW) | {"load_names": []}, NOW, more=3)
    assert Png[:8] == b"\x89PNG\r\n\x1a\n" and Clean("ʚ🌸ɞ lucy", 20) == "lucy"
    assert Draw([], B.Summary([], [], NOW), NOW)[:4] == b"\x89PNG"
    from core.ticket_terminal import Wrap
    assert Wrap("Para avisar de un acosador, pedófilo y groomer", 30) == ("Para avisar de un acosador,", "pedófilo y groomer") and Wrap("corto", 30) == ("corto", "")
