"""
The Plaza's chat in Discord (see core/city/chat.py): /plaza chat #canal ties a channel to the Plaza on the website.
What is written in that channel shows up in the Plaza, and deleting a message here takes it off the Plaza's chat.
"""

import logging
import time

import discord
from discord import app_commands
from discord.ext import commands

from core.city import chat as C

logger = logging.getLogger(__name__)
LOJI_RED = discord.Color.from_rgb(150, 12, 18)


class Plaza(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
        self.chat = C.Chat(client.db, client)

    async def cog_unload(self):
        await self.chat.Close()

    plaza = app_commands.Group(name="plaza", description="La Plaza de la web", guild_only=True)

    @plaza.command(name="chat", description="Unir un canal al chat de la Plaza (vacío para apagarlo)")
    @app_commands.describe(canal="El canal que se conecta con la Plaza: lo que se escribe en uno sale en el otro")
    @app_commands.default_permissions(manage_guild=True)
    async def ChatChannel(self, interaction: discord.Interaction, canal: discord.TextChannel | None = None):
        if not interaction.user.guild_permissions.manage_guild:
            return await interaction.response.send_message("Solo administración puede hacer esto.", ephemeral=True)
        if not canal:
            await self.chat.Disconnect(interaction.guild.id)
            await self.chat.Push({"t": "chat", "on": False})
            return await interaction.response.send_message("Listo, el chat de la Plaza está apagado.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        try:
            await self.chat.Connect(canal)
        except discord.Forbidden:
            return await interaction.followup.send(
                f"No puedo crear el webhook en {canal.mention}: necesito el permiso **Gestionar webhooks** ahí.", ephemeral=True)
        await self.chat.Push({"t": "chat", "on": True, "channel": canal.name})
        Embed = discord.Embed(
            color=LOJI_RED, title="🏮 Este canal está unido a la Plaza",
            description=("Lo que se escribe en la Plaza de la web sale aquí, con el nombre y la foto de quien lo escribe. "
                         "Y lo que escribas aquí se ve en la Plaza.\n\nEn la Plaza: sin enlaces y sin contenido NSFW."))
        try:
            await canal.send(embed=Embed)
        except discord.HTTPException:
            pass
        await interaction.followup.send(f"Listo, {canal.mention} ya está unido a la Plaza.", ephemeral=True)

    # ---------------- Discord -> Plaza ----------------
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot and not message.webhook_id:
            return
        Doc = await self.chat.Get(message.guild.id)
        if not Doc or message.channel.id != Doc["channel_id"] or self.chat.IsOurs(Doc, message):
            return
        if message.webhook_id or message.type not in (discord.MessageType.default, discord.MessageType.reply):
            return
        Text = C.FromDiscord(message)
        if not Text:
            return
        await self.chat.Push({"t": "say", "id": str(message.author.id), "name": message.author.display_name,
                              "avatar": C.Avatar(message.author), "text": Text, "from": "discord",
                              "mid": str(message.id), "ts": int(time.time() * 1000)})

    @commands.Cog.listener()
    async def on_raw_message_delete(self, payload: discord.RawMessageDeleteEvent):
        await self.Deleted(payload.guild_id, payload.channel_id, [payload.message_id])

    @commands.Cog.listener()
    async def on_raw_bulk_message_delete(self, payload: discord.RawBulkMessageDeleteEvent):
        await self.Deleted(payload.guild_id, payload.channel_id, list(payload.message_ids))

    async def Deleted(self, guild_id, channel_id, ids):
        if not guild_id:
            return
        Doc = await self.chat.Get(guild_id)
        if Doc and channel_id == Doc["channel_id"]:
            await self.chat.Push({"t": "delete", "mids": [str(i) for i in ids]})


async def setup(client: commands.Bot) -> None:
    await client.add_cog(Plaza(client))
