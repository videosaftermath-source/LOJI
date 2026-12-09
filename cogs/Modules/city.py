"""
Ciudad del Sótano (see core/city): keeps the city picture up to date in its channel, charges the weekly rent and
frees plots whose owners lost the role they need or left.

/ciudad ver · /ciudad casa · /ciudad canal (admins)
/casa: a picture of your house (or someone's) as it is right now. It also works in any chat, if the app is added to
your account (User Install), always about the server in WEB_GUILD / CUSTOM_GUILD.
"""

import asyncio
import hashlib
import io
import logging
import os

import discord
from discord import app_commands
from discord.ext import commands, tasks

from core.city import plan as P
from core.city import render as Render
from core.city import rules as R
from core.city.service import Name, Service, Who
from core.community import Store

logger = logging.getLogger(__name__)
LOJI_RED = discord.Color.from_rgb(150, 12, 18)
WHY_LOST = {
    "rent": "no se pudo cobrar la renta dos semanas seguidas",
    "role": "perdiste el rol que necesita ese barrio y pasaron los días de gracia",
}


def Site() -> str | None:
    Url = (os.getenv("WEB_PUBLIC_URL") or "").strip().rstrip("/")
    return f"{Url}/ciudad" if Url else None


class City(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
        self.drawn: dict[int, str] = {}  # guild -> what the last picture showed
        self.counts: dict[int, dict[int, int]] = {}  # guild -> user -> messages not saved yet

    async def cog_load(self):
        await Service().Setup()
        self.Picture.start()
        self.Rent.start()
        self.Flush.start()
        from core.city.market import DiscordNotify, Market

        City_ = Service()
        self.market = Market(City_.db, City_.eco, notify=DiscordNotify(self.client))
        await self.market.Setup()
        self.Auctions.start()

    async def cog_unload(self):
        self.Picture.cancel()
        self.Rent.cancel()
        self.Flush.cancel()
        self.Auctions.cancel()
        await self.Save()

    # ---------------- messages for the rent ----------------
    @commands.Cog.listener()
    async def on_economy_progress(self, guild_id: int, user_id: int, kind: str, amount: int):
        """The economy only reports the messages it paid for, so spam doesn't count towards the free rent."""
        if kind == "messages":
            Guild = self.counts.setdefault(guild_id, {})
            Guild[user_id] = Guild.get(user_id, 0) + int(amount)

    async def Save(self):
        Counts, self.counts = self.counts, {}
        for Guild, Users in Counts.items():
            try:
                await Service().Record(Guild, Users)
            except Exception:
                logger.exception(f"[City] Could not save the message counts of {Guild}")

    @tasks.loop(minutes=1)
    async def Flush(self):
        await self.Save()

    @tasks.loop(minutes=1)
    async def Auctions(self):
        """Closes the market's listings that ended (auctions go to their best bid)."""
        try:
            await self.market.Settle()  # the map's picture redraws itself if a plot changed hands
        except Exception:
            logger.exception("[City] Could not settle the market")

    async def Settings(self, guild_id: int) -> dict:
        return R.Merge((await Store().Get(guild_id))["city"])

    async def Night(self, guild_id: int) -> bool:
        """Whether it's night in the server's time zone (the economy's activity.utc_offset)."""
        from core.economy.config import EcoConfig

        try:
            Offset = int((await EcoConfig().Get(guild_id))["activity"]["utc_offset"])
        except Exception:
            Offset = -5
        return Render.IsNight(Offset)

    # ---------------- the picture in its channel ----------------
    @tasks.loop(minutes=5)
    async def Picture(self):
        for Guild in self.client.guilds:
            try:
                await self.Draw(Guild)
            except Exception:
                logger.exception(f"[City] Could not update the picture in {Guild.id}")

    @Picture.before_loop
    async def BeforePicture(self):
        await self.client.wait_until_ready()

    async def Draw(self, guild: discord.Guild, force: bool = False):
        S = await self.Settings(guild.id)
        Channel = guild.get_channel(int(S["channel"])) if S.get("channel") else None
        if not S["enabled"] or not isinstance(Channel, discord.TextChannel):
            return
        Owned = sorted(D["plot"] for D in await Service().Owned(guild.id))
        Night = await self.Night(guild.id)
        Sig = hashlib.sha1((",".join(Owned) + ("|night" if Night else "|day")).encode()).hexdigest()
        Message = None
        if S.get("message_id"):
            try:
                Message = await Channel.fetch_message(int(S["message_id"]))
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                Message = None
        if Message and not force and self.drawn.get(guild.id) == Sig:
            return
        Png = await asyncio.to_thread(Render.Draw, set(Owned), night=Night)
        File = discord.File(io.BytesIO(Png), filename="ciudad.png")
        Embed = discord.Embed(color=LOJI_RED, description=(
            f"**{sum(map(P.OnMap, Owned))}** de **{len(P.Plots())}** parcelas tienen dueño. "
            "Compra la tuya con tus monedas" + (f" en **[la web]({Site()})**." if Site() else " en la web del servidor.")))
        Embed.set_image(url="attachment://ciudad.png")
        Embed.set_footer(text="Se actualiza cada 5 minutos")
        if Message:
            await Message.edit(embed=Embed, attachments=[File])
        else:
            Message = await Channel.send(embed=Embed, file=File)
            await Store().Set(guild.id, "city", {"message_id": Message.id})
        self.drawn[guild.id] = Sig

    # ---------------- rent and grace ----------------
    @tasks.loop(hours=1)
    async def Rent(self):
        for Guild in self.client.guilds:
            try:
                await self.Sweep(Guild)
            except Exception:
                logger.exception(f"[City] Rent sweep failed in {Guild.id}")

    @Rent.before_loop
    async def BeforeRent(self):
        await self.client.wait_until_ready()

    async def Sweep(self, guild: discord.Guild):
        S = await self.Settings(guild.id)
        if not S["enabled"]:
            return
        Sections = await Store().Get(guild.id)
        await self.Save()

        async def Member(user_id: int):
            M = guild.get_member(user_id)
            if M:
                return M
            try:
                return await guild.fetch_member(user_id)
            except discord.NotFound:
                return None
            except discord.HTTPException:
                return False  # Discord is having trouble: don't count it as gone

        Lost = await Service().Sweep(guild.id, S, Member, lambda M: Who(M, Sections))
        for Doc, Why in Lost:
            M = guild.get_member(Doc["user_id"])
            Plot = P.Plot(Doc["plot"])
            if M and Plot and Why in WHY_LOST:
                try:
                    await M.send(embed=discord.Embed(color=LOJI_RED, description=(
                        f"🏚️ Perdiste tu parcela **{Name(Plot)}** en {guild.name}: {WHY_LOST[Why]}.")))
                except discord.HTTPException:
                    pass
        if Lost:
            await self.Draw(guild)

    # ---------------- commands ----------------
    ciudad = app_commands.Group(name="ciudad", description="Ciudad del Sótano: la ciudad del servidor", guild_only=True)

    @ciudad.command(name="ver", description="Ver la ciudad y cuántas parcelas quedan")
    async def Ver(self, interaction: discord.Interaction):
        await interaction.response.defer()
        Owned = {D["plot"] for D in await Service().Owned(interaction.guild.id)}
        Png = await asyncio.to_thread(Render.Draw, Owned, night=await self.Night(interaction.guild.id))
        Embed = discord.Embed(color=LOJI_RED, description=(
            f"**{len(P.Plots()) - sum(map(P.OnMap, Owned))}** parcelas libres." + (f" Cómpralas en **[la web]({Site()})**." if Site() else "")))
        Embed.set_image(url="attachment://ciudad.png")
        await interaction.followup.send(embed=Embed, file=discord.File(io.BytesIO(Png), filename="ciudad.png"))

    @ciudad.command(name="casa", description="Ver dónde vive alguien")
    @app_commands.describe(miembro="A quién (tú si lo dejas vacío)")
    async def Casa(self, interaction: discord.Interaction, miembro: discord.Member | None = None):
        Who_ = miembro or interaction.user
        from core.city.home import SPECIAL, Special

        Docs = await Service().Mine(interaction.guild.id, Who_.id)
        Titles = Special(await self.Settings(interaction.guild.id), Who_.id)
        if not Docs and not Titles:
            Text = "Todavía no tienes casa." if Who_ == interaction.user else f"{Who_.mention} todavía no tiene casa."
            return await interaction.response.send_message(Text, ephemeral=True)
        Lines = [f"🏯 **{SPECIAL[H]}**" for H in Titles]
        Lines += [f"{'🏠' if P.OnMap(D['plot']) else '🏢'} **{Name(P.Plot(D['plot']))}** · {P.BARRIOS[D['barrio']]['about']}" for D in Docs if P.Plot(D["plot"])]
        Embed = discord.Embed(color=LOJI_RED, title=f"La casa de {Who_.display_name}", description="\n".join(Lines))
        Embed.set_thumbnail(url=Who_.display_avatar.url)
        await interaction.response.send_message(embed=Embed)

    @ciudad.command(name="canal", description="Elegir el canal donde LOJI muestra la ciudad")
    @app_commands.describe(canal="El canal (vacío para quitarlo)")
    @app_commands.default_permissions(manage_guild=True)
    async def Canal(self, interaction: discord.Interaction, canal: discord.TextChannel | None = None):
        if not interaction.user.guild_permissions.manage_guild:
            return await interaction.response.send_message("Solo administración puede hacer esto.", ephemeral=True)
        await Store().Set(interaction.guild.id, "city", {"channel": canal.id if canal else None, "message_id": None})
        self.drawn.pop(interaction.guild.id, None)
        if not canal:
            return await interaction.response.send_message("Listo, la ciudad ya no se muestra en ningún canal.", ephemeral=True)
        await interaction.response.send_message(f"Listo, la ciudad se verá en {canal.mention} y se actualizará cada 5 minutos.", ephemeral=True)
        try:
            await self.Draw(interaction.guild, force=True)
        except discord.HTTPException:
            await interaction.followup.send(f"No pude publicar en {canal.mention}: revisa mis permisos ahí.", ephemeral=True)

    @ciudad.command(name="cuadros", description="Elegir el canal privado donde LOJI guarda las imágenes de los Cuadros")
    @app_commands.describe(canal="Un canal que solo vea el staff (borrar un mensaje ahí quita esa imagen)")
    @app_commands.default_permissions(manage_guild=True)
    async def Cuadros(self, interaction: discord.Interaction, canal: discord.TextChannel):
        if not interaction.user.guild_permissions.manage_guild:
            return await interaction.response.send_message("Solo administración puede hacer esto.", ephemeral=True)
        await Store().Set(interaction.guild.id, "city", {"gallery_channel": canal.id})
        await interaction.response.send_message(
            f"Listo, las imágenes de los Cuadros se guardarán en {canal.mention}. Para quitar una, borra su mensaje ahí.",
            ephemeral=True)

    @ciudad.command(name="emperador", description="Elegir quién vive en el Palacio Imperial")
    @app_commands.describe(miembro="El Emperador (vacío para dejar el palacio sin dueño)")
    @app_commands.default_permissions(manage_guild=True)
    async def Emperador(self, interaction: discord.Interaction, miembro: discord.Member | None = None):
        if not interaction.user.guild_permissions.manage_guild:
            return await interaction.response.send_message("Solo administración puede hacer esto.", ephemeral=True)
        await Store().Set(interaction.guild.id, "city", {"emperor": miembro.id if miembro else None})
        await interaction.response.send_message(
            f"{miembro.mention} vive ahora en el Palacio Imperial." if miembro else "El palacio queda sin dueño.",
            ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    @ciudad.command(name="consejo", description="Elegir quién vive en una casa del Consejo Supremo")
    @app_commands.describe(asiento="Del 1 al 5", miembro="Quién (vacío para dejar la casa libre)")
    @app_commands.default_permissions(manage_guild=True)
    async def Consejo(self, interaction: discord.Interaction, asiento: app_commands.Range[int, 1, 5], miembro: discord.Member | None = None):
        if not interaction.user.guild_permissions.manage_guild:
            return await interaction.response.send_message("Solo administración puede hacer esto.", ephemeral=True)
        Seats = list(R.Merge((await Store().Get(interaction.guild.id))["city"])["council"]) + [None] * 5
        Seats = Seats[:5]
        Seats[asiento - 1] = miembro.id if miembro else None
        await Store().Set(interaction.guild.id, "city", {"council": Seats})
        await interaction.response.send_message(
            f"{miembro.mention} vive ahora en la casa {asiento} del Consejo." if miembro else f"La casa {asiento} del Consejo queda libre.",
            ephemeral=True, allowed_mentions=discord.AllowedMentions.none())


    # ---------------- /casa: the house in a picture ----------------
    def HomeGuild(self, interaction: discord.Interaction) -> int | None:
        """The city's server: the one this command is used in, or (in DMs and other servers) the bot's own."""
        Env = (os.getenv("WEB_GUILD") or os.getenv("CUSTOM_GUILD") or "").strip()
        if Env.isdigit():
            return int(Env)
        return interaction.guild.id if interaction.guild else None

    async def Houses(self, guild_id: int, user_id: int) -> list[str]:
        """Every house someone lives in: their plots and flats, the palace, a Council house."""
        from core.city.home import Special

        return Special(await self.Settings(guild_id), user_id) + [D["plot"] for D in await Service().Mine(guild_id, user_id) if P.Plot(D["plot"])]

    async def HousePicture(self, guild_id: int, viewer: int, owner: int, home: str) -> tuple[str, bytes]:
        from core.city import snapshot as SN
        from core.city.home import Homes
        from core.city.visits import Visits
        from core.city.wardrobe import Wardrobe

        City_ = Service()
        S = await self.Settings(guild_id)
        H = await Homes(City_.db, City_.eco).Open(guild_id, home, S)
        V = Visits(City_.db)
        await V.Enter(guild_id, home, H["owner"], viewer)  # a closed house can't be looked into either
        Inside = [H["owner"], *[U for U in await V.Visitors(guild_id, home) if U != H["owner"]]]
        Looks = await Wardrobe(City_.db, City_.eco).Looks(guild_id, [U for U in Inside if U])
        People = [Looks[U] for U in Inside if U in Looks]
        Png = await asyncio.to_thread(SN.Draw, H["kind"], H["items"], People, await self.Night(guild_id))
        return H["name"], Png

    @app_commands.command(name="casa", description="Una foto de tu casa (o la de alguien) tal y como está ahora")
    @app_commands.describe(miembro="De quién (tú si lo dejas vacío)", cual="Si tiene varias: 1, 2, 3...")
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def Foto(self, interaction: discord.Interaction, miembro: discord.User | None = None,
                   cual: app_commands.Range[int, 1, 5] = 1):
        Who_ = miembro or interaction.user
        G = self.HomeGuild(interaction)
        if not G:
            return await interaction.response.send_message("No sé de qué servidor es la ciudad.", ephemeral=True)
        Mine = Who_.id == interaction.user.id
        Homes_ = await self.Houses(G, Who_.id)
        if not Homes_:
            Text = "Todavía no tienes casa." if Mine else f"{Who_.display_name} todavía no tiene casa."
            Site_ = Site()
            return await interaction.response.send_message(Text + (f" Cómprala en [la web]({Site_})." if Site_ and Mine else ""), ephemeral=True)
        if cual > len(Homes_):
            return await interaction.response.send_message(f"Solo hay {len(Homes_)}.", ephemeral=True)
        Home = Homes_[cual - 1]
        await interaction.response.defer()
        try:
            Title, Png = await self.HousePicture(G, interaction.user.id, Who_.id, Home)
        except R.CityError as e:
            return await interaction.followup.send(str(e), ephemeral=True)
        Url = (os.getenv("WEB_PUBLIC_URL") or "").strip().rstrip("/")
        Embed = discord.Embed(color=LOJI_RED, title=f"{Title} · casa de {Who_.display_name}",
                              url=f"{Url}/ciudad/casa/{Home}" if Url else None)
        if len(Homes_) > 1:
            Embed.set_footer(text=f"Casa {cual} de {len(Homes_)} · cambia con la opción «cual»")
        Embed.set_image(url="attachment://casa.png")
        await interaction.followup.send(embed=Embed, file=discord.File(io.BytesIO(Png), filename="casa.png"))


async def setup(client: commands.Bot) -> None:
    await client.add_cog(City(client))
