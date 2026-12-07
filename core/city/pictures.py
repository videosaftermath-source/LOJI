"""
The Cuadros' images live in Discord: LOJI posts each one in a private channel (city.gallery_channel) and keeps the
message. Discord's links expire, so the website asks for a fresh one when someone looks (cached for a while).
Staff remove a picture by deleting its message in that channel.
"""

import io
import time

import discord

from core.city import rules as R

TTL = 3600  # how long a link is reused


class Pictures:
    def __init__(self, bot, guild):
        """bot: the discord client; guild: () -> the guild."""
        self.bot = bot
        self.guild = guild
        self.cache: dict[tuple[int, int], tuple[str, float]] = {}

    def Check(self, data: bytes) -> str:
        """The real format of the image ("png", "jpeg"...), or CityError if it isn't one."""
        from PIL import Image

        try:
            with Image.open(io.BytesIO(data)) as I:
                Format = (I.format or "").lower()
                I.verify()
        except Exception:
            raise R.CityError("Ese archivo no es una imagen.", 415)
        if Format not in ("png", "jpeg", "gif", "webp"):
            raise R.CityError("Sube una imagen PNG, JPG, GIF o WEBP.", 415)
        return Format

    async def Upload(self, guild_id: int, member, data: bytes, content_type: str, settings: dict) -> tuple[int, int]:
        Format = self.Check(data)
        Id = (settings or {}).get("gallery_channel")
        Guild = self.guild()
        Channel = Guild.get_channel(int(Id)) if Guild and Id else None
        if not isinstance(Channel, discord.TextChannel):
            raise R.CityError("El staff todavía no eligió el canal de los cuadros (/ciudad cuadros).", 503)
        Ext = "jpg" if Format == "jpeg" else Format
        try:
            Message = await Channel.send(
                f"Cuadro de {member.mention} ({member.id})", allowed_mentions=discord.AllowedMentions.none(),
                file=discord.File(io.BytesIO(data), filename=f"cuadro.{Ext}"))
        except discord.HTTPException:
            raise R.CityError("Discord no aceptó la imagen. Prueba con otra.", 502)
        return Channel.id, Message.id

    async def Url(self, channel_id: int, message_id: int) -> str | None:
        Key = (int(channel_id), int(message_id))
        Hit = self.cache.get(Key)
        if Hit and Hit[1] > time.time():
            return Hit[0]
        Channel = self.bot.get_channel(Key[0])
        if not Channel:
            return None
        try:
            Message = await Channel.fetch_message(Key[1])
        except (discord.NotFound, discord.Forbidden):
            self.cache.pop(Key, None)
            return None
        except discord.HTTPException:
            return Hit[0] if Hit else None
        if not Message.attachments:
            return None
        Url = Message.attachments[0].url
        self.cache[Key] = (Url, time.time() + TTL)
        return Url

    async def Delete(self, channel_id: int, message_id: int):
        self.cache.pop((int(channel_id), int(message_id)), None)
        Channel = self.bot.get_channel(int(channel_id))
        try:
            if Channel:
                await Channel.get_partial_message(int(message_id)).delete()
        except discord.HTTPException:
            pass
