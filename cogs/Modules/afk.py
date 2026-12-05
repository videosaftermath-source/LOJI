"""/afk [razón]: see core/afk.py."""

import logging
import time

import discord
from discord import app_commands
from discord.ext import commands

from core.afk import COLLECTION, MAX_MENTIONS, NOTICE_COOLDOWN, SHOWN, TAG, AfkNick, Aware, CleanReason, Duration, IsBack, Now, Safe, EMOJI

logger = logging.getLogger(__name__)
LOJI_RED = discord.Color.from_rgb(150, 12, 18)
NONE = discord.AllowedMentions.none()
EMOJI_COPIES = "afk_emojis"  # emoji id -> the application emoji LOJI made from it


def Db():
    from core.db import db

    return db


def Key(guild_id: int, user_id: int) -> str:
    return f"{guild_id}:{user_id}"


def Plain(name: str) -> str:
    return discord.utils.escape_markdown(name[len(TAG):] if name.startswith(TAG) else name)


def Footer(embed: discord.Embed, guild: discord.Guild) -> discord.Embed:
    Me = guild.me
    embed.set_footer(text="LOJI · AFK", icon_url=Me.display_avatar.url if Me else None)
    return embed


def BackEmbed(member: discord.Member, doc: dict, now) -> discord.Embed:
    Since = Aware(doc["since"])
    embed = discord.Embed(title=f"De vuelta, {Plain(member.display_name)}", color=LOJI_RED)
    Lines = [f"Estuviste ausente **{Duration((now - Since).total_seconds())}**."]
    if doc.get("reason"):
        Lines.append(f"-# Te fuiste por: {Safe(doc['reason'])}")
    Mentions = doc.get("mentions") or []
    if Mentions:
        Total = len(Mentions)
        Lines.append(f"\n**Te mencionaron {Total if Total < MAX_MENTIONS else f'{MAX_MENTIONS}+'} {'vez' if Total == 1 else 'veces'}**")
        for M in reversed(Mentions[-SHOWN:]):  # the newest first
            Lines.append(f"**{discord.utils.escape_markdown(M['name'][:32])}** · {discord.utils.format_dt(Aware(M['at']), 'R')} · [Ver mensaje]({M['jump']})")
        if Total > SHOWN:
            Lines.append(f"-# y {Total - SHOWN} más")
    else:
        Lines.append("\n-# Nadie te mencionó mientras no estabas.")
    embed.description = "\n".join(Lines)
    if member.display_avatar:
        embed.set_thumbnail(url=member.display_avatar.url)
    return Footer(embed, member.guild)


def NoticeEmbed(member: discord.Member, doc: dict) -> discord.Embed:
    embed = discord.Embed(color=LOJI_RED)
    embed.description = f"**{Plain(member.display_name)}** está AFK desde {discord.utils.format_dt(Aware(doc['since']), 'R')}."
    if doc.get("reason"):
        embed.description += f"\n-# {Safe(doc['reason'])}"
    return Footer(embed, member.guild)


class Afk(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
        self.away: dict[int, set[int]] = {}  # guild -> people AFK (so most messages need no database)
        self.cooldown: dict[tuple, float] = {}

    async def Emojis(self, text: str | None) -> str | None:
        """Emojis from servers LOJI isn't in wouldn't show (Discord prints :name:): they're copied once as LOJI's own
        emojis and the reason uses the copy."""
        if not text or not EMOJI.search(text):
            return text
        import aiohttp

        Out = text
        for M in set(EMOJI.findall(text)):
            Animated, Name, Id = M
            Token = f"<{Animated}:{Name}:{Id}>"
            if self.client.get_emoji(int(Id)):
                continue  # LOJI can already use it
            Known = await Db()[EMOJI_COPIES].find_one({"_id": Id})
            if not Known:
                try:
                    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as Session:
                        async with Session.get(f"https://cdn.discordapp.com/emojis/{Id}.{'gif' if Animated else 'png'}") as R:
                            if R.status != 200:
                                continue
                            Image = await R.read()
                    Copy = await self.client.create_application_emoji(name=f"e{Id}"[:32], image=Image)
                except (aiohttp.ClientError, discord.HTTPException, TimeoutError) as e:
                    logger.warning(f"[AFK] Couldn't copy emoji {Id}: {e}")
                    continue
                Known = {"_id": Id, "text": str(Copy)}
                await Db()[EMOJI_COPIES].update_one({"_id": Id}, {"$set": {"text": Known["text"]}}, upsert=True)
            Out = Out.replace(Token, Known["text"])
        return Out

    async def Away(self, guild_id: int) -> set[int]:
        if guild_id not in self.away:
            Docs = await Db()[COLLECTION].find({"guild_id": guild_id}, {"user_id": 1}).to_list(length=None)
            self.away[guild_id] = {D["user_id"] for D in Docs}
        return self.away[guild_id]

    @app_commands.command(name="afk", description="Ponte AFK: aviso a quien te mencione y al volver te digo dónde te mencionaron")
    @app_commands.describe(razon="Por qué te vas (opcional)")
    @app_commands.guild_only()
    async def afk(self, interaction: discord.Interaction, razon: app_commands.Range[str, 1, 200] | None = None):
        Guild, Member = interaction.guild, interaction.user
        Reason = await self.Emojis(CleanReason(razon))
        Doc = await Db()[COLLECTION].find_one({"_id": Key(Guild.id, Member.id)})
        if Doc:  # already away: just a new reason
            await Db()[COLLECTION].update_one({"_id": Doc["_id"]}, {"$set": {"reason": Reason}})
            Doc["reason"] = Reason
            return await interaction.response.send_message(embed=NoticeEmbed(Member, Doc), allowed_mentions=NONE)
        Changed, Note, OldNick = False, None, Member.nick  # before changing it
        Me = Guild.me
        if Member.id == Guild.owner_id or not Me.guild_permissions.manage_nicknames or Member.top_role >= Me.top_role:
            Note = "No puedo cambiar tu apodo, pero el AFK funciona igual."
        else:
            try:
                await Member.edit(nick=AfkNick(Member.display_name), reason="AFK")
                Changed = True
            except discord.HTTPException:
                Note = "No pude cambiar tu apodo, pero el AFK funciona igual."
        Doc = {"_id": Key(Guild.id, Member.id), "guild_id": Guild.id, "user_id": Member.id, "reason": Reason, "since": Now(),
               "old_nick": OldNick, "nick_set": Changed, "mentions": []}
        await Db()[COLLECTION].replace_one({"_id": Doc["_id"]}, Doc, upsert=True)
        (await self.Away(Guild.id)).add(Member.id)
        embed = discord.Embed(color=LOJI_RED, description=f"**{Plain(Member.display_name)}** ahora está AFK."
                              + (f"\n-# {Safe(Reason)}" if Reason else "") + (f"\n-# {Note}" if Note else ""))
        await interaction.response.send_message(embed=Footer(embed, Guild), allowed_mentions=NONE)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot or message.webhook_id:
            return
        Away = await self.Away(message.guild.id)
        if not Away:
            return
        if message.author.id in Away:
            await self.Back(message)
        Mentioned = [M for M in message.mentions if M.id in Away and M.id != message.author.id and isinstance(M, discord.Member)]
        for Person in Mentioned:
            await self.Mentioned(message, Person)

    async def Back(self, message: discord.Message):
        Guild, Member = message.guild, message.author
        Doc = await Db()[COLLECTION].find_one({"_id": Key(Guild.id, Member.id)})
        if not Doc:
            self.away.get(Guild.id, set()).discard(Member.id)
            return
        if not IsBack(Doc["since"], Now()):
            return  # a message right after /afk
        Doc = await Db()[COLLECTION].find_one_and_delete({"_id": Doc["_id"]})
        self.away.get(Guild.id, set()).discard(Member.id)
        if not Doc:
            return  # another message already brought them back
        if Doc.get("nick_set") and (Member.nick or "").startswith(TAG.strip()):
            try:
                await Member.edit(nick=Doc.get("old_nick"), reason="Volvió del AFK")
            except discord.HTTPException:
                pass
        try:
            await message.reply(embed=BackEmbed(Member, Doc, Now()), mention_author=False, allowed_mentions=NONE)
        except discord.HTTPException:
            pass

    async def Mentioned(self, message: discord.Message, person: discord.Member):
        Guild = message.guild
        Mention = {"message_id": message.id, "author_id": message.author.id, "name": message.author.display_name,
                   "jump": message.jump_url, "at": Now()}
        Doc = await Db()[COLLECTION].find_one({"_id": Key(Guild.id, person.id)})
        if not Doc:
            self.away.get(Guild.id, set()).discard(person.id)
            return
        await Db()[COLLECTION].update_one({"_id": Doc["_id"]}, {"$push": {"mentions": {"$each": [Mention], "$slice": -MAX_MENTIONS}}})  # atomic
        Key_ = (person.id, message.channel.id)
        Clock = time.monotonic()
        if Clock - self.cooldown.get(Key_, -1e9) < NOTICE_COOLDOWN:
            return
        self.cooldown[Key_] = Clock
        try:
            await message.reply(embed=NoticeEmbed(person, Doc), mention_author=False, allowed_mentions=NONE)
        except discord.HTTPException:
            pass


async def setup(client: commands.Bot) -> None:
    await client.add_cog(Afk(client))
