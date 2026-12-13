"""/karma dar · quitar · ver, and the ranking in /top karma (see core/karma.py). The total lives on the profile card document (shown on /perfil)."""

import asyncio
import logging

import discord
from discord import app_commands
from discord.ext import commands

from core import karma as K
from core.community import Store

logger = logging.getLogger(__name__)
LOJI_RED = discord.Color.from_rgb(150, 12, 18)
CARDS = "profile_cards"


def Db():
    from core.db import db

    return db


def Key(guild_id: int, user_id: int) -> str:
    return f"{guild_id}:{user_id}"


def Coins(n: int) -> str:
    return f"{int(n):,}".replace(",", ".")


async def Total(guild_id: int, user_id: int) -> int:
    Doc = await Db()[CARDS].find_one({"_id": Key(guild_id, user_id)}, {"karma": 1})
    return int((Doc or {}).get("karma") or 0)


class Karma(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
        self.locks: dict[int, asyncio.Lock] = {}

    karma = app_commands.Group(name="karma", description="Dale (o quítale) karma a quien se lo merece", guild_only=True)

    async def Today(self, member: discord.Member, take: bool = False) -> tuple[int, int, object, dict]:
        """(given or taken today, allowed today, the day's start, settings). Giving and taking count apart."""
        from cogs.Modules.Community.icons import IsBooster
        from core import vip

        Config = await Store().Get(member.guild.id)
        S = Config["karma"]
        Start = K.DayStart(K.Now(), Config["levels"].get("utc_offset") or 0)
        Done = await Db()[K.LOG].count_documents({"guild_id": member.guild.id, "giver": member.id, "at": {"$gte": Start}, **K.KindFilter(take)})
        Allowed = K.TakeAllowance(vip.MemberTier(member), S) if take else K.Allowance(IsBooster(member), vip.MemberTier(member), S)
        return Done, Allowed, Start, Config

    async def CanGive(self, member: discord.Member, config: dict) -> bool:
        """The required role, or (if it's a rank role) having its points: ranks replace each other, so an
        Asentado no longer wears Visitante."""
        Needed = K.RequiredRole(config["karma"], config["levels"])
        if not Needed or not member.guild.get_role(Needed):
            return True
        Threshold = next((int(R["xp"]) for R in config["levels"].get("roles") or [] if R.get("role") == Needed), None)
        if Threshold is None:
            return any(R.id == Needed for R in member.roles)
        Doc = await Db()["levels"].find_one({"_id": Key(member.guild.id, member.id)}, {"xp": 1})
        return int((Doc or {}).get("xp") or 0) >= Threshold or any(R.id == Needed for R in member.roles)

    @karma.command(name="dar", description="Dale karma a alguien (con un motivo, si quieres)")
    @app_commands.describe(persona="A quién", motivo="Por qué (opcional, se ve en el mensaje)")
    async def dar(self, interaction: discord.Interaction, persona: discord.Member, motivo: str | None = None):
        Giver, Guild = interaction.user, interaction.guild
        if persona.id == Giver.id:
            return await interaction.response.send_message("El karma propio no cuenta. Buen intento.", ephemeral=True)
        if persona.bot:
            return await interaction.response.send_message("Los bots no necesitan karma (yo ya soy perfecta).", ephemeral=True)
        async with self.locks.setdefault(Giver.id, asyncio.Lock()):
            Given, Allowed, Start, Config = await self.Today(Giver)
            if not await self.CanGive(Giver, Config):
                Role = Guild.get_role(K.RequiredRole(Config["karma"], Config["levels"]) or 0)
                return await interaction.response.send_message(f"Para dar karma necesitas el rol {Role.mention} (chatea un poco y llega solo).", ephemeral=True,
                                                                allowed_mentions=discord.AllowedMentions.none())
            if Given >= Allowed:
                return await interaction.response.send_message(f"Ya diste tus **{Allowed}** karma de hoy. Mañana más.", ephemeral=True)
            Same = await Db()[K.LOG].count_documents({"guild_id": Guild.id, "giver": Giver.id, "receiver": persona.id, "at": {"$gte": Start}, **K.KindFilter(False)})
            if Same >= int(Config["karma"]["per_target"]):
                return await interaction.response.send_message(f"Hoy ya le diste karma a **{persona.display_name}**. Reparte un poco.", ephemeral=True)
            Reason = K.CleanReason(motivo)
            await Db()[K.LOG].insert_one({"guild_id": Guild.id, "giver": Giver.id, "receiver": persona.id, "at": K.Now(), "reason": Reason})
            Doc = await Db()[CARDS].find_one_and_update({"_id": Key(Guild.id, persona.id)},
                                                        {"$inc": {"karma": 1}, "$set": {"guild_id": Guild.id, "user_id": persona.id}},
                                                        upsert=True, return_document=True)
        Now_ = int((Doc or {}).get("karma") or 0) or await Total(Guild.id, persona.id)
        embed = discord.Embed(color=LOJI_RED, description=f"**{discord.utils.escape_markdown(Giver.display_name)}** le dio karma a {persona.mention}"
                              + (f"\n> {discord.utils.escape_markdown(Reason)}" if Reason else ""))
        embed.set_footer(text=f"{persona.display_name} tiene {Coins(Now_)} de karma · te quedan {Allowed - Given - 1} hoy")
        await interaction.response.send_message(content=persona.mention, embed=embed, allowed_mentions=discord.AllowedMentions(users=[persona], roles=False, everyone=False))

    @karma.command(name="quitar", description="Quítale karma a alguien (con un motivo, si quieres)")
    @app_commands.describe(persona="A quién", motivo="Por qué (opcional, se ve en el mensaje)")
    async def quitar(self, interaction: discord.Interaction, persona: discord.Member, motivo: str | None = None):
        Taker, Guild = interaction.user, interaction.guild
        if persona.id == Taker.id:
            return await interaction.response.send_message("¿Quitarte karma a ti mismo? Eso es terapia, no un comando.", ephemeral=True)
        if persona.bot:
            return await interaction.response.send_message("A los bots no se les quita karma (a mí menos).", ephemeral=True)
        async with self.locks.setdefault(Taker.id, asyncio.Lock()):
            Taken, Allowed, Start, Config = await self.Today(Taker, take=True)
            if not await self.CanGive(Taker, Config):
                Role = Guild.get_role(K.RequiredRole(Config["karma"], Config["levels"]) or 0)
                return await interaction.response.send_message(f"Para quitar karma necesitas el rol {Role.mention} (chatea un poco y llega solo).", ephemeral=True,
                                                                allowed_mentions=discord.AllowedMentions.none())
            if Taken >= Allowed:
                return await interaction.response.send_message(f"Ya quitaste tus **{Allowed}** karma de hoy. Mañana más.", ephemeral=True)
            Same = await Db()[K.LOG].count_documents({"guild_id": Guild.id, "giver": Taker.id, "receiver": persona.id, "at": {"$gte": Start}, **K.KindFilter(True)})
            if Same >= int(Config["karma"]["per_target"]):
                return await interaction.response.send_message(f"Hoy ya le quitaste karma a **{persona.display_name}**. Déjalo respirar.", ephemeral=True)
            # Never below 0: only if they have some.
            Doc = await Db()[CARDS].find_one_and_update({"_id": Key(Guild.id, persona.id), "karma": {"$gte": 1}}, {"$inc": {"karma": -1}}, return_document=True)
            if Doc is None:
                return await interaction.response.send_message(f"**{persona.display_name}** no tiene karma que quitar.", ephemeral=True)
            Reason = K.CleanReason(motivo)
            await Db()[K.LOG].insert_one({"guild_id": Guild.id, "giver": Taker.id, "receiver": persona.id, "at": K.Now(), "reason": Reason, "kind": K.TAKE})
        Now_ = int(Doc.get("karma") or 0)
        embed = discord.Embed(color=LOJI_RED, description=f"**{discord.utils.escape_markdown(Taker.display_name)}** le quitó karma a {persona.mention}"
                              + (f"\n> {discord.utils.escape_markdown(Reason)}" if Reason else ""))
        embed.set_footer(text=f"{persona.display_name} tiene {Coins(Now_)} de karma · te quedan {Allowed - Taken - 1} para quitar hoy")
        await interaction.response.send_message(embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @karma.command(name="ver", description="Cuánto karma tienes tú (o alguien)")
    async def ver(self, interaction: discord.Interaction, persona: discord.Member | None = None):
        Member = persona or interaction.user
        Points = await Total(interaction.guild.id, Member.id)
        Rank = await Db()[CARDS].count_documents({"guild_id": interaction.guild.id, "karma": {"$gt": Points}}) + 1 if Points else None
        Text = f"**{discord.utils.escape_markdown(Member.display_name)}** tiene **{Coins(Points)}** de karma" + (f" · puesto **#{Rank}**" if Rank else "")
        if Member.id == interaction.user.id:
            Given, Allowed, _, _ = await self.Today(Member)
            Taken, TakeAllowed, _, _ = await self.Today(Member, take=True)
            Text += f"\n-# Hoy puedes dar {max(0, Allowed - Given)} más (de {Allowed}) y quitar {max(0, TakeAllowed - Taken)} (de {TakeAllowed})."
        await interaction.response.send_message(embed=discord.Embed(color=LOJI_RED, description=Text), ephemeral=Member.id == interaction.user.id)

    async def TopKarma(self, interaction: discord.Interaction):
        Docs = await Db()[CARDS].find({"guild_id": interaction.guild.id, "karma": {"$gt": 0}}).sort("karma", -1).limit(10).to_list(length=10)
        Lines = [f"`#{I}` <@{D['user_id']}> · **{Coins(D['karma'])}**" for I, D in enumerate(Docs, 1)]
        embed = discord.Embed(title="Karma", color=LOJI_RED, description="\n".join(Lines) or "Nadie tiene karma todavía. Sé el primero en dar: `/karma dar`.")
        embed.set_footer(text="/karma dar para repartir · /karma quitar para bajarle los humos a alguien")
        await interaction.response.send_message(embed=embed, allowed_mentions=discord.AllowedMentions.none())


async def setup(client: commands.Bot) -> None:
    await client.add_cog(Karma(client))
