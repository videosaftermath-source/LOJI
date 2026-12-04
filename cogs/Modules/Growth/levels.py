"""
Levels (see core/levels.py): XP for chatting, roles by XP, /niveles ver · top · era-tatsu · xp,
and the "new era" launch steps (import Tatsu's ranking, take the old level roles away, give the Era Tatsu role).
"""

import asyncio
import logging
import time

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
from pymongo import ReturnDocument

from core import levels as L
from core.community import Store

logger = logging.getLogger(__name__)
LOJI_RED = discord.Color.from_rgb(150, 12, 18)
NONE = discord.AllowedMentions.none()
ROLE_DELAY = 0.4  # seconds between role changes in the bulk steps


def Db():
    from core.db import db

    return db


async def Settings(guild_id: int) -> dict:
    return (await Store().Get(guild_id))["levels"]


def Key(guild_id: int, user_id: int) -> str:
    return f"{guild_id}:{user_id}"


def Admin(member: discord.Member) -> bool:
    P = member.guild_permissions
    return P.administrator or P.manage_guild


class TatsuError(Exception):
    """Message is safe to show."""


async def TatsuPage(session: aiohttp.ClientSession, key: str, guild_id: int, offset: int) -> list[dict]:
    for Attempt in range(3):
        async with session.get(f"{L.TATSU_API}/guilds/{guild_id}/rankings/all", params={"offset": offset},
                               headers={"Authorization": key}) as R:
            if R.status == 429:
                Reset = R.headers.get("X-RateLimit-Reset")
                await asyncio.sleep(max(1.0, float(Reset) - time.time()) if Reset else 5.0)
                continue
            if R.status == 401:
                raise TatsuError("Tatsu dice que la clave no es válida.")
            if R.status >= 400:
                Data = await R.json(content_type=None)
                raise TatsuError(f"Tatsu respondió {R.status}: {(Data or {}).get('message', '')}".strip())
            return (await R.json(content_type=None)).get("rankings") or []
    raise TatsuError("Tatsu está limitando las peticiones; prueba en un rato.")


class Levels(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
        self.cooldown: dict[tuple, float] = {}
        self.jobs: dict[int, dict] = {}  # guild -> {"name", "done", "total", "error", "finished"}

    async def cog_load(self):
        try:
            await Db()[L.LEVELS].create_index([("guild_id", 1), ("xp", -1)])
        except Exception:
            pass

    # ---------------- earning XP ----------------

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot or message.webhook_id or not isinstance(message.author, discord.Member):
            return
        S = await Settings(message.guild.id)
        if not S["enabled"]:
            return
        Channel = message.channel
        Parent = getattr(Channel, "parent_id", None)
        if Channel.id not in S["channels"] and Parent not in S["channels"]:
            return
        Clock = time.monotonic()
        K = (message.guild.id, message.author.id)
        if Clock - self.cooldown.get(K, -1e9) < int(S["cooldown"]):
            return
        self.cooldown[K] = Clock
        try:
            await self.Give(message.author, S, message)
        except Exception as e:
            logger.warning(f"[Levels] XP for {message.author.id} failed: {e!r}")

    async def Give(self, member: discord.Member, s: dict, message: discord.Message | None = None, amount: int | None = None) -> dict:
        """Adds XP (a random grant with their multiplier, or `amount` from staff) and fixes their reward roles."""
        from core.supporters import IsSupporter

        Roles = {R.id for R in member.roles}
        if amount is None:
            Time, _ = L.TimeBonus(s, L.Now())
            amount = L.Grant(s, L.Multiplier(Roles, s["multipliers"], IsSupporter(member.guild.id, member.id), s["supporter_bonus"]) * Time)
        Doc = await Db()[L.LEVELS].find_one_and_update(
            {"_id": Key(member.guild.id, member.id)},
            {"$inc": {"xp": amount, "messages": 1 if message else 0}, "$set": {"guild_id": member.guild.id, "user_id": member.id, "last_at": L.Now()}},
            upsert=True, return_document=ReturnDocument.AFTER,
        )
        if Doc["xp"] < 0:  # staff took more than they had
            Doc = await Db()[L.LEVELS].find_one_and_update({"_id": Doc["_id"]}, {"$set": {"xp": 0}}, return_document=ReturnDocument.AFTER)
        New, Old = int(Doc["xp"]), int(Doc["xp"]) - amount
        if message and L.Level(New, s["curve"]) > L.Level(Old, s["curve"]) and s.get("reaction"):
            try:
                await message.add_reaction(s["reaction"])
            except discord.HTTPException:
                pass
        await self.FixRoles(member, New, s, message.channel if message else None)
        return Doc

    async def FixRoles(self, member: discord.Member, xp: int, s: dict, channel=None):
        Add, Remove = L.RoleChanges({R.id for R in member.roles}, xp, s)
        Guild = member.guild
        AddRoles = [R for R in (Guild.get_role(I) for I in Add) if R]
        RemoveRoles = [R for R in (Guild.get_role(I) for I in Remove) if R]
        if not AddRoles and not RemoveRoles:
            return
        try:
            if RemoveRoles:
                await member.remove_roles(*RemoveRoles, reason="Niveles: rol por XP")
            if AddRoles:
                await member.add_roles(*AddRoles, reason="Niveles: rol por XP")
        except discord.HTTPException as e:
            return logger.warning(f"[Levels] Roles for {member.id}: {e}")
        if AddRoles and channel and s.get("role_message"):
            Top = max(AddRoles, key=lambda R: next((int(X["xp"]) for X in L.Rewards(s) if X["role"] == R.id), 0))
            Next = L.NextReward(xp, s)
            NextRole = Guild.get_role(Next["role"]) if Next else None
            Text = (s["role_message"].replace("{user}", member.mention).replace("{rol}", Top.mention).replace("{nivel}", str(L.Level(xp, s["curve"])))
                    .replace("{siguiente}", f"{NextRole.mention} ({L.Coins(Next['xp'])} XP)" if NextRole else "la cima, no hay más arriba"))
            try:
                await channel.send(Text, allowed_mentions=NONE)
            except discord.HTTPException:
                pass

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        """Someone from the Tatsu era coming back gets the Era Tatsu role again."""
        if member.bot:
            return
        try:
            S = await Settings(member.guild.id)
            Role = member.guild.get_role(S.get("era_role") or 0)
            if not Role:
                return
            Era = await Db()[L.TATSU].find_one({"_id": Key(member.guild.id, member.id)})
            if Era and int(Era["score"]) >= int(S["era_min"]):
                await member.add_roles(Role, reason="Niveles: Era Tatsu")
        except Exception as e:
            logger.warning(f"[Levels] Era role on join for {member.id}: {e!r}")

    # ---------------- commands ----------------

    niveles = app_commands.Group(name="niveles", description="Niveles por chatear", guild_only=True)

    @niveles.command(name="ver", description="Tu nivel (o el de otra persona)")
    async def ver(self, interaction: discord.Interaction, miembro: discord.Member | None = None):
        from core.supporters import IsSupporter

        Member = miembro or interaction.user
        S = await Settings(interaction.guild.id)
        Doc = await Db()[L.LEVELS].find_one({"_id": Key(interaction.guild.id, Member.id)}) or {}
        Xp = int(Doc.get("xp") or 0)
        Lv, Done, Need = L.Progress(Xp, S["curve"])
        Rank = await Db()[L.LEVELS].count_documents({"guild_id": interaction.guild.id, "xp": {"$gt": Xp}}) + 1 if Xp else None
        embed = discord.Embed(color=Member.colour if Member.colour.value else LOJI_RED)
        embed.set_author(name=Member.display_name, icon_url=Member.display_avatar.url)
        embed.description = (f"## Nivel {Lv}\n{L.Bar(Done, Need)} `{L.Coins(Done)}/{L.Coins(Need)}`\n"
                             f"**{L.Coins(Xp)}** XP" + (f" · puesto **#{Rank}**" if Rank else " · todavía sin XP"))
        Next = L.NextReward(Xp, S)
        NextRole = interaction.guild.get_role(Next["role"]) if Next else None
        if NextRole:
            embed.add_field(name="Siguiente rol", value=f"{NextRole.mention} en {L.Coins(Next['xp'] - Xp)} XP", inline=True)
        X = L.Multiplier({R.id for R in Member.roles}, S["multipliers"], IsSupporter(interaction.guild.id, Member.id), S["supporter_bonus"])
        Time, Why = L.TimeBonus(S, L.Now())
        if X * Time > 1:
            embed.add_field(name="Multiplicador", value=f"x{X * Time:g}" + (f" · incluye x{Time:g} por {Why}" if Why else ""), inline=True)
        Era = await Db()[L.TATSU].find_one({"_id": Key(interaction.guild.id, Member.id)})
        if Era:
            embed.add_field(name="Era Tatsu", value=f"#{Era['rank']} · {L.Coins(Era['score'])} pts", inline=True)
        embed.set_footer(text="LOJI · la nueva era")
        await interaction.response.send_message(embed=embed, allowed_mentions=NONE)

    async def Board(self, interaction: discord.Interaction, collection: str, field: str, title: str, page: int):
        Curve = (await Settings(interaction.guild.id))["curve"]
        Docs = await Db()[collection].find({"guild_id": interaction.guild.id}).sort(field, -1).skip((page - 1) * 10).limit(10).to_list(length=10)
        Lines = []
        for I, D in enumerate(Docs, (page - 1) * 10 + 1):
            Extra = f"nivel {L.Level(D['xp'], Curve)} · {L.Coins(D['xp'])} XP" if field == "xp" else f"{L.Coins(D['score'])} pts"
            Lines.append(f"`#{I}` <@{D['user_id']}> · {Extra}")
        embed = discord.Embed(title=title, color=LOJI_RED, description="\n".join(Lines) or "Nadie todavía.")
        Mine = await Db()[collection].find_one({"_id": Key(interaction.guild.id, interaction.user.id)})
        if Mine:
            Pos = (Mine["rank"] if field == "score" else await Db()[collection].count_documents({"guild_id": interaction.guild.id, field: {"$gt": Mine[field]}}) + 1)
            embed.set_footer(text=f"Página {page} · tú: #{Pos}")
        else:
            embed.set_footer(text=f"Página {page}")
        await interaction.response.send_message(embed=embed, allowed_mentions=NONE)

    @niveles.command(name="top", description="Ranking de niveles")
    async def top(self, interaction: discord.Interaction, pagina: app_commands.Range[int, 1, 500] = 1):
        await self.Board(interaction, L.LEVELS, "xp", "Ranking · la nueva era", pagina)

    @niveles.command(name="era-tatsu", description="El salón de la fama de la era Tatsu")
    async def era(self, interaction: discord.Interaction, pagina: app_commands.Range[int, 1, 500] = 1):
        await self.Board(interaction, L.TATSU, "score", "Salón de la fama · Era Tatsu", pagina)

    @niveles.command(name="xp", description="Da o quita XP a alguien (negativo para quitar). Solo administración")
    async def xp(self, interaction: discord.Interaction, miembro: discord.Member, cantidad: app_commands.Range[int, -10_000_000, 10_000_000]):
        if not Admin(interaction.user):
            return await interaction.response.send_message("Solo administración.", ephemeral=True)
        if cantidad == 0 or miembro.bot:
            return await interaction.response.send_message("Nada que hacer.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        S = await Settings(interaction.guild.id)
        Doc = await self.Give(miembro, S, None, cantidad)
        await interaction.followup.send(f"{miembro.mention} ahora tiene **{L.Coins(Doc['xp'])}** XP (nivel {L.Level(Doc['xp'], S['curve'])}).", ephemeral=True, allowed_mentions=NONE)

    # ---------------- the launch steps (from /config) ----------------

    def Job(self, guild_id: int) -> dict | None:
        return self.jobs.get(guild_id)

    def Busy(self, guild_id: int) -> bool:
        J = self.jobs.get(guild_id)
        return bool(J and not J.get("finished"))

    def Start(self, guild: discord.Guild, name: str, work) -> str:
        if self.Busy(guild.id):
            return f"Ya hay un paso en marcha: **{self.jobs[guild.id]['name']}**."
        Job = self.jobs[guild.id] = {"name": name, "done": 0, "total": 0, "error": None, "finished": False}

        async def Run():
            try:
                await work(Job)
            except Exception as e:
                Job["error"] = str(e) if isinstance(e, TatsuError) else repr(e)
                logger.exception(f"[Levels] {name} failed in {guild.id}: {e!r}")
            finally:
                Job["finished"] = True
        asyncio.create_task(Run())
        return f"En marcha: **{name}**. Pulsa **Actualizar** para ver cómo va."

    async def ImportTatsu(self, guild: discord.Guild, by: int, job: dict):
        S = await Settings(guild.id)
        if not S.get("tatsu_key"):
            raise TatsuError("Falta la clave de Tatsu.")
        Count, Offset = 0, 0
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as Session:
            while True:
                Page = await TatsuPage(Session, S["tatsu_key"], guild.id, Offset)
                for R in Page:
                    User = int(R["user_id"])
                    await Db()[L.TATSU].update_one({"_id": Key(guild.id, User)},
                                                   {"$set": {"guild_id": guild.id, "user_id": User, "score": int(R["score"]), "rank": int(R["rank"])}},
                                                   upsert=True)
                Count += len(Page)
                job["done"] = Count
                if len(Page) < L.TATSU_PAGE:
                    break
                Offset += L.TATSU_PAGE
                await asyncio.sleep(L.TATSU_DELAY)
        await Store().Set(guild.id, "levels", {"imported": {"at": L.Now(), "count": Count, "by": by}})

    async def StripRoles(self, guild: discord.Guild, job: dict):
        """Takes the XP reward roles away from everyone (the reset). XP earned with LOJI gives them back."""
        S = await Settings(guild.id)
        if not guild.chunked:
            await guild.chunk()
        Roles = [R for R in (guild.get_role(X["role"]) for X in L.Rewards(S)) if R]
        Members = {M for R in Roles for M in R.members if not M.bot}
        job["total"] = len(Members)
        for M in Members:
            Mine = [R for R in Roles if R in M.roles]
            Doc = await Db()[L.LEVELS].find_one({"_id": Key(guild.id, M.id)})
            Keep = set(L.Reached(int((Doc or {}).get("xp") or 0), S))  # what they already earned with LOJI stays
            Mine = [R for R in Mine if R.id not in Keep]
            if Mine:
                try:
                    await M.remove_roles(*Mine, reason="Niveles: nueva era (reinicio)")
                except discord.HTTPException as e:
                    logger.warning(f"[Levels] Couldn't strip {M.id}: {e}")
                await asyncio.sleep(ROLE_DELAY)
            job["done"] += 1

    async def GiveEra(self, guild: discord.Guild, job: dict):
        S = await Settings(guild.id)
        Role = guild.get_role(S.get("era_role") or 0)
        if not Role:
            raise TatsuError("Elige primero el rol Era Tatsu.")
        if not guild.chunked:
            await guild.chunk()
        Docs = await Db()[L.TATSU].find({"guild_id": guild.id, "score": {"$gte": int(S["era_min"])}}).to_list(length=None)
        Present = [guild.get_member(D["user_id"]) for D in Docs]
        Present = [M for M in Present if M and Role not in M.roles]
        job["total"] = len(Present)
        for M in Present:
            try:
                await M.add_roles(Role, reason="Niveles: Era Tatsu")
            except discord.HTTPException as e:
                logger.warning(f"[Levels] Era role for {M.id}: {e}")
            await asyncio.sleep(ROLE_DELAY)
            job["done"] += 1


async def setup(client: commands.Bot) -> None:
    await client.add_cog(Levels(client))
