import asyncio
from types import SimpleNamespace as N

import cogs.Modules.dbwatch as dw


def test_alerts_once_when_down_and_once_when_back():
    Said, State = [], {"ok": True}

    class Col:
        async def update_one(self, *a, **k):
            if not State["ok"]:
                raise RuntimeError("No replica set members match selector Primary()")

    class Channel:
        async def send(self, text, allowed_mentions=None):
            Said.append(text)

    Cog = dw.DbWatch.__new__(dw.DbWatch)
    Cog.client = N(db={"Health": Col()}, get_channel=lambda i: Channel() if i == dw.CHANNEL else None)
    Cog.fails, Cog.down = 0, False
    run = lambda: asyncio.run(Cog.Step())
    run()
    assert Said == []
    State["ok"] = False
    run()
    assert Said == []  # one failure isn't enough
    run(); run(); run()
    assert Said == [dw.DOWN]  # told once
    State["ok"] = True
    run(); run()
    assert Said == [dw.DOWN, dw.UP]
    assert "perdido la conexión a la base de datos, puede presentar fallas" in dw.DOWN
