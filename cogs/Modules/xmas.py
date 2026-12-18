"""
El Arbolito en Discord: /arbol ver enseña el árbol de alguien (o el tuyo) tal y como se ve en la web, con los regalos
que tiene debajo (cerrados: lo de dentro solo lo ve quien lo abre). Solo durante la temporada (1 dic - 6 ene).
It also works in any chat if the app is added to your account, always about the website's server.
"""

import asyncio
import io
import os

import discord
from discord import app_commands
from discord.ext import commands

from core import xmas as X
from core import xmas_picture as XP

LOJI_RED = discord.Color.from_rgb(150, 12, 18)


class Xmas(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client

    arbol = app_commands.Group(name="arbol", description="El Arbolito de Navidad de LOJI",
                               allowed_installs=app_commands.AppInstallationType(guild=True, user=True),
                               allowed_contexts=app_commands.AppCommandContext(guild=True, dm_channel=True, private_channel=True))

    @arbol.command(name="ver", description="Una foto de tu árbol de Navidad (o el de alguien) con sus regalos")
    @app_commands.describe(miembro="De quién (tú si lo dejas vacío)")
    async def Ver(self, interaction: discord.Interaction, miembro: discord.User | None = None):
        Web = self.client.get_cog("Web")
        Tree = getattr(Web, "xmas", None)
        if not Tree:
            return await interaction.response.send_message("El Arbolito no está disponible ahora mismo.", ephemeral=True)
        Who = miembro or interaction.user
        if Who.bot:
            return await interaction.response.send_message("Los bots no tienen árbol. 🎄", ephemeral=True)
        try:
            Snap = await Tree.Snapshot(Who.id)
        except X.XmasError as e:
            return await interaction.response.send_message(str(e), ephemeral=True)
        Mine = Who.id == interaction.user.id
        Url = (os.getenv("WEB_PUBLIC_URL") or "").strip().rstrip("/")
        if not Snap["tree"] and not Snap["gifts"]:
            Text = "Todavía no has decorado tu árbol." if Mine else f"{Who.display_name} todavía no ha decorado su árbol."
            return await interaction.response.send_message(Text + (f" Hazlo en [la web]({Url}/arbolito)." if Url else ""), ephemeral=True)
        await interaction.response.defer()
        Colors = {K: H for K, (_, H) in X.GIFT_COLORS.items()}
        Png = await asyncio.to_thread(XP.Draw, Snap["tree"], Snap["gifts"], Who.id, Colors)
        N, Opened = len(Snap["gifts"]), sum(1 for G in Snap["gifts"] if G["opened"])
        Link = f"{Url}/arbolito?de={Who.id}" if Url and not Mine else f"{Url}/arbolito" if Url else None
        Embed = discord.Embed(color=LOJI_RED, title=f"🎄 Árbol de {Who.display_name}", url=Link)
        Embed.description = ("Sin regalos todavía." if not N else f"🎁 **{N}** regalo{'s' if N != 1 else ''} bajo el árbol"
                             + (f" · {Opened} abierto{'s' if Opened != 1 else ''}" if Opened else ""))
        if Link and not Mine and Snap["season"]["can_give"]:
            Embed.description += f"\n[Déjale un regalo]({Link})"
        Embed.set_image(url="attachment://arbol.png")
        await interaction.followup.send(embed=Embed, file=discord.File(io.BytesIO(Png), filename="arbol.png"))


async def setup(client: commands.Bot) -> None:
    await client.add_cog(Xmas(client))
