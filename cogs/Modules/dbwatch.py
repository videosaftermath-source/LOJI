"""
Database watchdog: every minute LOJI writes a tiny heartbeat to Mongo. Writes need the primary, so this
notices when the bot can only read (or can't reach the database at all).

After FAILS_TO_ALERT failed checks in a row it tells #chat-supremo once; when a check works again it says
so, also once. Nothing is sent while the state doesn't change.
"""

import asyncio
import logging
from datetime import datetime, timezone

import discord
from discord.ext import commands, tasks

logger = logging.getLogger(__name__)
CHANNEL = 1447970286522597457  # ♡﹕🍵・chat-supremo
EVERY_SECONDS = 60
TIMEOUT_SECONDS = 20
FAILS_TO_ALERT = 2
DOWN = "⚠️ **LOJI ha perdido la conexión a la base de datos, puede presentar fallas.**"
UP = "✅ LOJI ha recuperado la conexión a la base de datos."
NONE = discord.AllowedMentions.none()


class DbWatch(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
        self.fails = 0
        self.down = False
        self.Check.start()

    def cog_unload(self):
        self.Check.cancel()

    async def Healthy(self) -> bool:
        try:
            await asyncio.wait_for(
                self.client.db["Health"].update_one({"_id": "heartbeat"}, {"$set": {"at": datetime.now(timezone.utc)}}, upsert=True),
                TIMEOUT_SECONDS,
            )
            return True
        except Exception as e:
            logger.warning("[DbWatch] heartbeat failed: %r", e)
            return False

    async def Say(self, text: str):
        Channel = self.client.get_channel(CHANNEL)
        if Channel:
            try:
                await Channel.send(text, allowed_mentions=NONE)
            except discord.HTTPException:
                logger.exception("[DbWatch] couldn't post")

    async def Step(self):
        if await self.Healthy():
            self.fails = 0
            if self.down:
                self.down = False
                await self.Say(UP)
            return
        self.fails += 1
        if not self.down and self.fails >= FAILS_TO_ALERT:
            self.down = True
            await self.Say(DOWN)

    @tasks.loop(seconds=EVERY_SECONDS)
    async def Check(self):
        await self.Step()

    @Check.before_loop
    async def BeforeCheck(self):
        await self.client.wait_until_ready()


async def setup(client: commands.Bot):
    await client.add_cog(DbWatch(client))
