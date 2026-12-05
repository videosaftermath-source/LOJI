"""
Levels (see core/levels.py): XP for chatting, roles by XP, /rank, /niveles top · era-tatsu · puntos,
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


async def WeeklySettings(guild_id: int) -> dict:
    return (await Store().Get(guild_id))["weekly"]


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

        from core import weekly as W

        Roles = {R.id for R in member.roles}
        Weekly = None
        if amount is None:
            Weekly = await WeeklySettings(member.guild.id)
            Time, _ = L.TimeBonus(s, L.Now())
            Prize = W.Bonus(Weekly, member.id, L.Now())  # last week's podium: a multiplier this week
            amount = L.Grant(s, L.Multiplier(Roles, s["multipliers"], IsSupporter(member.guild.id, member.id), s["supporter_bonus"]) * Time * Prize)
        if Weekly is not None and Weekly.get("enabled"):  # only points earned chatting count for the weekly top
            Week = W.CurrentWeek(L.Now(), Weekly, s.get("utc_offset") or 0)
            await Db()[W.WEEK].update_one({"guild_id": member.guild.id, "week": Week, "user_id": member.id}, {"$inc": {"xp": amount}}, upsert=True)
        Doc = await Db()[L.LEVELS].find_one_and_update(
            {"_id": Key(member.guild.id, member.id)},
            {"$inc": {"xp": amount, "messages": 1 if message else 0}, "$set": {"guild_id": member.guild.id, "user_id": member.id, "last_at": L.Now()}},
            upsert=True, return_document=ReturnDocument.AFTER,
        )
        if Doc["xp"] < 0:  # staff took more than they had
            Doc = await Db()[L.LEVELS].find_one_and_update({"_id": Doc["_id"]}, {"$set": {"xp": 0}}, return_document=ReturnDocument.AFTER)
        await self.FixRoles(member, int(Doc["xp"]), s, message.channel if message else None)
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
            Text = (s["role_message"].replace("{user}", member.mention).replace("{rol}", Top.mention).replace("{puntos}", L.Coins(xp))
                    .replace("{siguiente}", f"{NextRole.mention} ({L.Coins(Next['xp'])} puntos)" if NextRole else "la cima, no hay más arriba"))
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

    niveles = app_commands.Group(name="niveles", description="Puntos por chatear y roles", guild_only=True)

    @app_commands.command(name="rank", description="Tu tarjeta: puntos, puesto y siguiente rol (o la de otra persona)")
    @app_commands.guild_only()
    async def rank(self, interaction: discord.Interaction, miembro: discord.Member | None = None):
        from cogs.Modules.Growth.cards import CardFile

        await interaction.response.defer()
        await interaction.followup.send(file=await CardFile(miembro or interaction.user))

    async def Board(self, interaction: discord.Interaction, collection: str, field: str, title: str, page: int):
        Docs = await Db()[collection].find({"guild_id": interaction.guild.id}).sort(field, -1).skip((page - 1) * 10).limit(10).to_list(length=10)
        Lines = []
        for I, D in enumerate(Docs, (page - 1) * 10 + 1):
            Extra = f"{L.Coins(D['xp'] if field == 'xp' else D['score'])} puntos"
            Lines.append(f"`#{I}` <@{D['user_id']}> · {Extra}")
        embed = discord.Embed(title=title, color=LOJI_RED, description="\n".join(Lines) or "Nadie todavía.")
        Mine = await Db()[collection].find_one({"_id": Key(interaction.guild.id, interaction.user.id)})
        if Mine:
            Pos = (Mine["rank"] if field == "score" else await Db()[collection].count_documents({"guild_id": interaction.guild.id, field: {"$gt": Mine[field]}}) + 1)
            embed.set_footer(text=f"Página {page} · tú: #{Pos}")
        else:
            embed.set_footer(text=f"Página {page}")
        await interaction.response.send_message(embed=embed, allowed_mentions=NONE)

    @app_commands.command(name="leveledroles", description="Los roles de rango y los puntos que pide cada uno")
    @app_commands.guild_only()
    async def leveledroles(self, interaction: discord.Interaction):
        from core.supporters import IsSupporter

        Guild, Member = interaction.guild, interaction.user
        S = await Settings(Guild.id)
        Rewards = [R for R in L.Rewards(S) if Guild.get_role(R["role"])]
        if not Rewards:
            return await interaction.response.send_message("Todavía no hay roles de rango configurados.", ephemeral=True)
        Doc = await Db()[L.LEVELS].find_one({"_id": Key(Guild.id, Member.id)}) or {}
        Mine = int(Doc.get("xp") or 0)
        Next = L.NextReward(Mine, S)
        Lines = []
        for I, R in enumerate(Rewards, 1):
            Role = Guild.get_role(R["role"])
            if Mine >= int(R["xp"]):
                Mark = "✓"
            elif Next and Next["role"] == R["role"]:
                Mark = "▸"
            else:
                Mark = "·"
            Lines.append(f"`{I:02d}` {Mark} {Role.mention} · **{L.Coins(R['xp'])}** puntos")
        Top = Guild.get_role(Rewards[-1]["role"])
        embed = discord.Embed(title="Roles de rango", color=Top.colour if Top and Top.colour.value else LOJI_RED)
        embed.description = (
            "Chatea en los canales del servidor y gana entre "
            f"**{S['min_xp']} y {S['max_xp']}** puntos por mensaje (como mucho cada {S['cooldown'] // 60 if S['cooldown'] >= 60 else S['cooldown']} "
            f"{'min' if S['cooldown'] >= 60 else 's'}). Te quedas con el rol más alto que alcances.\n\n" + "\n".join(Lines)
        )
        if Next:
            NextRole = Guild.get_role(Next["role"])
            Progress = f"Tienes **{L.Coins(Mine)}** puntos · te faltan **{L.Coins(int(Next['xp']) - Mine)}** para {NextRole.mention if NextRole else 'el siguiente'}"
        else:
            Progress = f"Tienes **{L.Coins(Mine)}** puntos · **todos los roles conseguidos**"
        embed.add_field(name="Tu progreso", value=Progress, inline=False)
        Extras = []
        Time, Why = L.TimeBonus(S, L.Now())
        if Why:
            Extras.append(f"Ahora mismo: **x{Time:g}** por {Why}")
        elif float(S.get("weekend_x") or 1) > 1:
            Extras.append(f"Fines de semana: **x{S['weekend_x']:g}**")
        if float(S.get("supporter_bonus") or 1) > 1:
            Extras.append(f"Con el tag o la vanity: **+{round((S['supporter_bonus'] - 1) * 100):g} %**" + (" (lo tienes)" if IsSupporter(Guild.id, Member.id) else ""))
        for M in S.get("multipliers") or []:
            Role = Guild.get_role(M["role"])
            if Role:
                Extras.append(f"{Role.mention}: **x{M['x']:g}**")
        if Extras:
            embed.add_field(name="Más puntos", value="\n".join(Extras)[:1024], inline=False)
        embed.set_footer(text="✓ conseguido · ▸ el siguiente · /rank para ver tu tarjeta", icon_url=Guild.icon.url if Guild.icon else None)
        await interaction.response.send_message(embed=embed, allowed_mentions=NONE)

    @niveles.command(name="top", description="Ranking de puntos")
    async def top(self, interaction: discord.Interaction, pagina: app_commands.Range[int, 1, 500] = 1):
        await self.Board(interaction, L.LEVELS, "xp", "Ranking · la nueva era", pagina)

    @niveles.command(name="semanal", description="Cómo va el top semanal: quién gana esta semana y cuándo cierra")
    async def semanal(self, interaction: discord.Interaction):
        from core import weekly as W

        Config = await Store().Get(interaction.guild.id)
        S, Offset = Config["weekly"], Config["levels"].get("utc_offset") or 0
        if not S["enabled"]:
            return await interaction.response.send_message("El top semanal no está activado.", ephemeral=True)
        Week = W.CurrentWeek(L.Now(), S, Offset)
        Close = W.Aware(S.get("next_close")) or W.NextClose(L.Now(), S, Offset)
        Docs = await Db()[W.WEEK].find({"guild_id": interaction.guild.id, "week": Week}).sort("xp", -1).limit(10).to_list(length=10)
        Positions = int(S["positions"])
        Lines = []
        for I, D in enumerate(Docs, 1):
            Prize = W.Prize(S, I) if I <= Positions else None
            Mark = " ·  premio" if Prize else ""
            Lines.append(f"`#{I}` <@{D['user_id']}> · **{L.Coins(D['xp'])}** puntos{Mark}")
        embed = discord.Embed(title="Top semanal", color=LOJI_RED, description="\n".join(Lines) or "Nadie ha ganado puntos esta semana todavía. El podio está libre.")
        embed.add_field(name="Cierra", value=f"{discord.utils.format_dt(Close, 'R')} · {discord.utils.format_dt(Close, 'f')}", inline=True)
        embed.add_field(name="Con premio", value=f"Los **{Positions}** primeros", inline=True)
        Mine = await Db()[W.WEEK].find_one({"guild_id": interaction.guild.id, "week": Week, "user_id": interaction.user.id})
        if Mine:
            Pos = await Db()[W.WEEK].count_documents({"guild_id": interaction.guild.id, "week": Week, "xp": {"$gt": Mine["xp"]}}) + 1
            embed.set_footer(text=f"Tú: #{Pos} con {L.Coins(Mine['xp'])} puntos esta semana")
        else:
            embed.set_footer(text="Todavía no tienes puntos esta semana: a chatear")
        await interaction.response.send_message(embed=embed, allowed_mentions=NONE)

    @niveles.command(name="era-tatsu", description="El salón de la fama de la era Tatsu")
    async def era(self, interaction: discord.Interaction, pagina: app_commands.Range[int, 1, 500] = 1):
        await self.Board(interaction, L.TATSU, "score", "Salón de la fama · Era Tatsu", pagina)

    @niveles.command(name="puntos", description="Da o quita puntos a alguien (negativo para quitar). Solo administración")
    async def puntos(self, interaction: discord.Interaction, miembro: discord.Member, cantidad: app_commands.Range[int, -10_000_000, 10_000_000]):
        if not Admin(interaction.user):
            return await interaction.response.send_message("Solo administración.", ephemeral=True)
        if cantidad == 0 or miembro.bot:
            return await interaction.response.send_message("Nada que hacer.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        S = await Settings(interaction.guild.id)
        Doc = await self.Give(miembro, S, None, cantidad)
        await interaction.followup.send(f"{miembro.mention} ahora tiene **{L.Coins(Doc['xp'])}** puntos.", ephemeral=True, allowed_mentions=NONE)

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
