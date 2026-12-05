import asyncio
import datetime
from types import SimpleNamespace as N



def test_a_close_cut_by_a_restart_is_finished_once(monkeypatch):
    import cogs.Events.on_ticket as ot
    from tests.economy.fakes import DB

    D = DB()
    Sent, Dms, Deleted = [], [], []

    async def Transcript(client, guild, tchannel, channel, panel, ticket, reason, member, msg, dm):
        Sent.append(ticket["_id"])

    async def Dm(user, guild, ticket, reason, member):
        Dms.append(ticket["_id"])
        return "✅ Enviado"

    async def Opener(client, guild, user_id):
        return N(id=user_id)
    monkeypatch.setattr(ot, "SendTranscript", Transcript)
    monkeypatch.setattr(ot, "ClosedDM", Dm)
    monkeypatch.setattr(ot, "Opener", Opener)

    class Channel:
        def __init__(self, id):
            self.id, self.name = id, f"reporte-{id}"

        async def delete(self, reason=None):
            Deleted.append(self.id)
            Channels.pop(self.id, None)
    Channels = {10: Channel(10), 11: Channel(11)}
    Guild = N(id=1, me=N(id=999), get_channel=lambda i: Channels.get(i) or (N(id=50) if i == 50 else None), get_member=lambda i: None)
    Now = datetime.datetime.now()
    asyncio.run(D["Panels"].insert_one({"name": "reporte", "guild": 1, "TranscriptChannel": 50}))
    asyncio.run(D["Tickets"].insert_many([
        # cut after the DM: only the transcript and the deletion are missing
        {"_id": "A", "GuildID": 1, "ChannelID": 10, "panel": "reporte", "UserID": 5, "closed": {"reason": "listo", "closer": 7, "closedAt": Now},
         "close_steps": {"dm": "✅ Enviado"}},
        # cut right after being marked closed: everything is missing
        {"_id": "B", "GuildID": 1, "ChannelID": 11, "panel": "reporte", "UserID": 6, "closed": {"reason": "x", "closer": 7, "closedAt": Now}},
        # its channel is already gone: just written down
        {"_id": "C", "GuildID": 1, "ChannelID": 12, "panel": "reporte", "UserID": 6, "closed": {"reason": "x", "closer": 7, "closedAt": Now}},
        # still open: not touched
        {"_id": "D", "GuildID": 1, "ChannelID": 13, "panel": "reporte", "UserID": 6, "closed": None},
    ]))
    Cog = ot.TicketsPublic.__new__(ot.TicketsPublic)
    Cog.client = N(db=D, get_guild=lambda i: Guild if i == 1 else None)
    assert asyncio.run(Cog.Resume()) == 2
    assert sorted(Sent) == ["A", "B"] and Dms == ["B"] and sorted(Deleted) == [10, 11]
    assert asyncio.run(D["Tickets"].find_one({"_id": "C"}))["close_steps"]["deleted"] is True
    assert asyncio.run(Cog.Resume()) == 0 and len(Sent) == 2  # never twice
