"""/top: every ranking in one place: dinero (economy), puntos, semanal (the weekly top) and karma."""

import discord
from discord import app_commands
from discord.ext import commands


class Rankings(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client

    top = app_commands.Group(name="top", description="Rankings del servidor: dinero, puntos, semanal y karma", guild_only=True)

    async def Missing(self, interaction: discord.Interaction, what: str):
        await interaction.response.send_message(f"{what} no está disponible ahora mismo.", ephemeral=True)

    @top.command(name="semanal", description="El top semanal: quién gana esta semana y cuándo cierra")
    async def semanal(self, interaction: discord.Interaction):
        Cog = self.client.get_cog("Levels")
        await (Cog.TopWeekly(interaction) if Cog else self.Missing(interaction, "El top semanal"))

    @top.command(name="puntos", description="Ranking de puntos de la nueva era")
    async def puntos(self, interaction: discord.Interaction, pagina: app_commands.Range[int, 1, 500] = 1):
        Cog = self.client.get_cog("Levels")
        await (Cog.TopPoints(interaction, pagina) if Cog else self.Missing(interaction, "El ranking de puntos"))

    @top.command(name="karma", description="Quién tiene más karma")
    async def karma(self, interaction: discord.Interaction):
        Cog = self.client.get_cog("Karma")
        await (Cog.TopKarma(interaction) if Cog else self.Missing(interaction, "El karma"))

    @top.command(name="dinero", description="Los más ricos del servidor")
    async def dinero(self, interaction: discord.Interaction):
        from cogs.Modules.Economy.basics import TopView
        from core.bot.Module import ModuleCheck
        from core.economy.constants import MODULE
        from core.economy.service import Economy

        Cog = self.client.get_cog("EconomyBasics")
        if not Cog or not await ModuleCheck(interaction.guild.id, MODULE):
            return await self.Missing(interaction, "La economía")
        Config = await Cog.config.Get(interaction.guild.id)
        Total = await Economy().CountRanked(interaction.guild.id)
        Pages = max(1, -(-Total // Config["leaderboard"]["page_size"]))
        await interaction.response.send_message(embed=await Cog.TopEmbed(interaction.guild, 0, interaction.user), view=TopView(Cog, interaction.guild, 0, Pages))


async def setup(client: commands.Bot) -> None:
    await client.add_cog(Rankings(client))
