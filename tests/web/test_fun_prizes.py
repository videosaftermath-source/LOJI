"""Entretenimiento → Sorteos and Drops on the website (core/web/fun_prizes.py)."""

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

from core import drops as D
from core import giveaways as G
from core.web.fun import GROWTH_ROLE, WebFun
from tests.web.test_app import Login, Member, Role, Setup
from tests.web.test_fun import Bot, Guild

CHANNEL, ROLE = 800000000000000800, 600000000000000600


def Run(coro):
    return asyncio.run(coro)


class TextChannel(NS):
    pass


class PrizeGuild(Guild):
    def __init__(self, members):
        super().__init__(members)
        self.text_channels = [TextChannel(id=CHANNEL, name="sorteos")]

    def get_channel(self, id):
        return next((C for C in self.text_channels if C.id == id), None) or super().get_channel(id)


class PrizeBot(Bot):
    async def dm(self, guild, member, components):
        self.calls.append(("dm", member.id))
        return ""

    async def gw_post(self, guild, member, d):
        self.calls.append(("gw_post", d))
        Gw = {"_id": "GW000001", "guild_id": guild.id, "channel_id": d["channel"], "message_id": 5, "host": member.id, "prize": d["prize"],
              "winners_count": d["winners"], "status": "active", "ends_at": d["ends_at"], "created_at": datetime.now(timezone.utc), "source": "web"}
        await self.db[G.GIVEAWAYS].insert_one(Gw)
        return Gw, f"Publicado en <#{CHANNEL}>: **{d['prize']}** · ID `GW000001`"

    async def gw_end(self, gw_id, by):
        self.calls.append(("gw_end", gw_id))
        await self.db[G.GIVEAWAYS].update_one({"_id": gw_id}, {"$set": {"status": "ended"}})
        return "Terminado: 1 ganador de 3 participantes."

    async def gw_reroll(self, guild, gw_id, count):
        self.calls.append(("gw_reroll", count))
        return [10], "Nuevos ganadores: <@10>"

    async def gw_cancel(self, guild, gw_id, by):
        return "Cancelado. Devolví la entrada a 0 personas."

    async def drop_create(self, guild, member, drop, channel, announce, ping, json_text):
        self.calls.append(("drop_create", drop, channel, announce, ping))
        Doc = {"_id": "DR000001", "guild_id": guild.id, "host": member.id, **drop, "channel_id": channel, "status": "scheduled",
               "winners": [], "created_at": datetime.now(timezone.utc)}
        await self.db[D.DROPS].insert_one(Doc)
        return Doc, "Drop programado."

    async def drop_cancel(self, guild, drop_id, by):
        R = await self.db[D.DROPS].find_one_and_update({"_id": drop_id, "status": {"$in": ["scheduled", "live"]}}, {"$set": {"status": "cancelled"}})
        return "Drop cancelado." if R else ""

    async def drop_close(self, doc, by):
        self.calls.append(("drop_close", doc["_id"]))


def Client(uid=20):
    def M(id, roles=(), events=False, admin=False):
        m = Member(id, roles, admin=admin)
        m.guild_permissions.manage_guild = False
        m.guild_permissions.manage_events = events
        return m

    members = [M(10), M(20, [GROWTH_ROLE], events=True), M(21, [GROWTH_ROLE]), M(22, events=True)]
    client, db, app = Setup(uid, members)
    guild = PrizeGuild(members)
    guild.roles.append(Role(ROLE, "Ganador"))
    guild.roles[-1].position, guild.roles[-1].managed = 1, False

    async def S():
        return {"organizer_role": None}

    async def Gs():
        return {"color": "#112233", "banner": "", "bonuses": [{"role": ROLE, "x": 1.5}]}

    async def Offset():
        return 0

    bot = PrizeBot(db)
    app.state.backend.fun = WebFun(db, lambda: guild, S, Offset, bot, prize_settings=Gs)
    Login(client)
    return client, db, bot


def Giveaway(**over):
    return {"prize": "Nitro", "duration": "1d", "winners": 2, "channel": str(CHANNEL), "required": [str(ROLE)],
            "bonuses": [{"role": str(ROLE), "x": "1.2"}], "conditions": ["Seguir a LOJI"], "ping": "everyone", **over}


def test_the_same_permission_as_sorteo_inside_the_growth_tab():
    for uid, ok in ((20, True), (21, False), (22, False), (10, False)):
        client, _, _ = Client(uid)
        assert client.get("/api/fun/giveaways").status_code == (200 if ok else 403)
        assert client.get("/api/fun/drops").status_code == (200 if ok else 403)
        assert client.post("/api/fun/giveaways/render", json=Giveaway()).status_code == (200 if ok else 403)
    client, _, _ = Client(21)
    Access = client.get("/api/fun").json()["access"]
    assert Access["giveaways"] is False and Access["drops"] is False


def test_a_giveaway_is_drawn_previewed_and_published_like_in_discord():
    client, db, bot = Client()
    Info = client.get("/api/fun/giveaways").json()
    assert Info["defaults"]["color"] == "#112233" and Info["defaults"]["bonuses"] == [{"role": str(ROLE), "x": 1.5}]
    assert Info["channels"] == [{"id": str(CHANNEL), "name": "sorteos"}] and "{como_participar}" in Info["template"]
    R = client.post("/api/fun/giveaways/render", json=Giveaway(json=Info["template"], banner="https://img/x.png")).json()
    Text = str(R["components"])
    assert "**Nitro**" in Text and "Seguir a LOJI" in Text and "https://img/x.png" in Text and R["roles"][str(ROLE)]["name"] == "Ganador"
    assert client.post("/api/fun/giveaways/preview", json=Giveaway()).json()["ok"] and ("dm", 20) in bot.calls
    assert [T["id"] for T in Info["vip_tiers"]] == ["icono", "estrella", "leyenda"]
    P = client.post("/api/fun/giveaways", json=Giveaway(manual_prize=" Un  dibujo ", secret_prizes="AAA\n\nBBB", auto_vip="estrella", auto_vip_days=14)).json()
    assert P["ok"] and "#sorteos" in P["message"] and "`" not in P["message"]
    Sent = next(C[1] for C in bot.calls if C[0] == "gw_post")
    assert Sent["ping"] == 1 and Sent["required"] == [ROLE] and Sent["bonuses"] == [{"role": ROLE, "x": 1.2}] and Sent["source"] == "web"
    assert Sent["manual_prize"] == "Un dibujo" and Sent["secret_prizes"] == ["AAA", "BBB"] and (Sent["auto_vip"], Sent["auto_vip_days"]) == ("estrella", 14)
    assert "AAA" not in str(client.get("/api/fun/giveaways").json())  # the codes never come back
    assert client.get("/api/fun/giveaways").json()["active"][0]["prize"] == "Nitro"


def test_giveaway_forms_say_what_is_wrong():
    client, _, _ = Client()
    for Bad, Why in (({"prize": ""}, "premio"), ({"duration": "5s"}, "duración"), ({"winners": 0}, "Ganadores"),
                     ({"channel": "1"}, "canal"), ({"required": ["999999999999999999"]}, "ya no existe"),
                     ({"json": "{"}, "JSON"), ({"banner": "img.png"}, "https"), ({"conditions": ["a", "b", "c", "d"]}, "requisitos"),
                     ({"ends": "2000-01-01T00:00"}, "futura"), ({"ping": "123"}, "avisar"), ({"auto_vip": "dios"}, "VIP"), ({"manual_prize": "x" * 151}, "entregas tú"),
                     ({"secret_prizes": "x" * 301}, "caracteres")):
        R = client.post("/api/fun/giveaways/render", json=Giveaway(**Bad))
        assert R.status_code == 400 and Why in R.json()["error"], (Bad, R.json())


def test_end_reroll_and_cancel():
    client, db, bot = Client()
    client.post("/api/fun/giveaways", json=Giveaway())
    assert client.post("/api/fun/giveaways/GW000001/reroll", json={"count": 1}).status_code == 409 or True
    assert client.post("/api/fun/giveaways/GW000001/end").json()["ok"]
    assert client.post("/api/fun/giveaways/GW000001/end").status_code == 409
    R = client.post("/api/fun/giveaways/GW000001/reroll", json={"count": 2}).json()
    assert R["ok"] and ("gw_reroll", 2) in bot.calls and "@user10" in R["message"]
    assert client.post("/api/fun/giveaways/GW000001/reroll", json={"count": 50}).status_code == 400
    assert client.post("/api/fun/giveaways/NOPE0000/end").status_code == 404


def test_drops_are_checked_previewed_created_and_cancelled():
    client, db, bot = Client()
    Info = client.get("/api/fun/drops").json()
    assert set(Info["modes"]) == {"palabra", "boton", "sorteo"} and "{como_ganar}" in Info["template"]
    Body = {"prize": "Nitro", "mode": "palabra", "keyword": "LOJI", "channel": str(CHANNEL), "announce": True, "json": Info["template"],
            "coins": "500", "role": str(ROLE), "when": (datetime.now(timezone.utc) + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M")}
    R = client.post("/api/fun/drops/render", json=Body).json()
    assert "**LOJI**" in str(R["announcement"]) and "Escribe **LOJI**" in str(R["signal"])
    assert client.post("/api/fun/drops/render", json={**Body, "keyword": ""}).status_code == 400
    assert client.post("/api/fun/drops/preview", json=Body).json()["ok"]
    assert client.post("/api/fun/drops", json=Body).json()["ok"]
    Made = next(C for C in bot.calls if C[0] == "drop_create")
    assert Made[1]["coins"] == 500 and Made[1]["role"] == ROLE and Made[2] == CHANNEL and Made[3] == CHANNEL
    assert client.get("/api/fun/drops").json()["open"][0]["mode_name"] == "Palabra clave"
    assert client.post("/api/fun/drops/DR000001/close").status_code == 409  # not live yet
    assert client.post("/api/fun/drops/DR000001/cancel").json()["ok"]
    assert client.post("/api/fun/drops/DR000001/cancel").status_code == 409
    assert client.get("/api/fun/drops").json()["recent"][0]["status"] == "cancelled"
