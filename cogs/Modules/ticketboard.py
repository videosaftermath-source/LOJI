"""Active tickets: /ticket activos (any ticket staff, private) and a live board LOJI edits every 15 minutes."""

import logging
import time
from datetime import datetime, timedelta, timezone

import discord
from discord.ext import commands, tasks

from core import ticket_board as B
from core.mail.config import Mail
from core.ticket_access import IsTicketStaff

logger = logging.getLogger(__name__)
TICKETS = "Tickets"
BOARDS = "TicketBoard"
EVERY_MINUTES = 15
BOARD_LINES = 15
COLOR = 0xC0392B
# Where the board goes until someone moves it with /ticket tablero (El Sótano: ║・🎫・tickets-activos).
SEEDS = {1277841018825478164: 1586251210460233789}
NONE = discord.AllowedMentions.none()


def Now() -> datetime:
    return datetime.now(timezone.utc)


def Clip(text: str, limit: int = 4000) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


class ActivosView(discord.ui.View):
    """Pages of /ticket activos (only whoever asked can move them)."""

    def __init__(self, owner: int, pages: list[list[dict]], head: str, title: str):
        super().__init__(timeout=600)
        self.owner, self.pages, self.head, self.title, self.page = owner, pages, head, title, 0
        self.Sync()

    def Embed(self) -> discord.Embed:
        Items = self.pages[self.page]
        Body = "\n".join(B.Line(t) for t in Items) or "*No hay tickets con este filtro.*"
        E = discord.Embed(title=self.title, description=Clip(self.head + "\n\n" + Body), color=COLOR)
        E.set_footer(text=f"Página {self.page + 1}/{len(self.pages)} · 🔴 sin reclamar · 🟠 esperando al staff · 🟡 esperando al usuario · ⏸️ pausado")
        return E

    def Sync(self):
        self.prev.disabled = self.page == 0
        self.next.disabled = self.page >= len(self.pages) - 1

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.owner

    @discord.ui.button(emoji="◀️", style=discord.ButtonStyle.secondary)
    async def prev(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page = max(0, self.page - 1)
        self.Sync()
        await interaction.response.edit_message(embed=self.Embed(), view=self)

    @discord.ui.button(emoji="▶️", style=discord.ButtonStyle.secondary)
    async def next(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page = min(len(self.pages) - 1, self.page + 1)
        self.Sync()
        await interaction.response.edit_message(embed=self.Embed(), view=self)


class TicketBoard(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
        self.Refresh.start()

    def cog_unload(self):
        self.Refresh.cancel()

    async def Open(self, guild: discord.Guild) -> list[dict]:
        """Open tickets whose channel still exists."""
        Docs = await self.client.db[TICKETS].find({"GuildID": guild.id, "closed": None, "ChannelID": {"$ne": None}}).to_list(length=None)
        return B.Moderation([t for t in Docs if guild.get_channel(t["ChannelID"])])

    async def Recent(self, guild: discord.Guild) -> list[dict]:
        Since = (Now() - timedelta(days=7)).timestamp()
        return B.Moderation(await self.client.db[TICKETS].find({"GuildID": guild.id, "closed": {"$ne": None}, "opened": {"$gte": Since}}).to_list(length=None))

    async def BoardEmbed(self, guild: discord.Guild) -> discord.Embed:
        Open = await self.Open(guild)
        S = B.Summary(Open, await self.Recent(guild), Now())
        Sorted = B.Sort(Open)
        Body = "\n".join(B.Line(t) for t in Sorted[:BOARD_LINES])
        if len(Sorted) > BOARD_LINES:
            Body += f"\n\n*…y {len(Sorted) - BOARD_LINES} más. La lista completa, con `/ticket activos`.*"
        E = discord.Embed(title="🎫 Tickets activos", description=Clip(B.SummaryText(S) + ("\n\n" + Body if Body else "")), color=COLOR)
        E.set_footer(text=f"Se actualiza cada {EVERY_MINUTES} minutos · sin los paneles de Crecimiento · 🔴 sin reclamar · 🟠 esperando al staff · 🟡 esperando al usuario · ⏸️ pausado")
        E.timestamp = Now()
        return E

    async def Post(self, guild: discord.Guild, doc: dict) -> bool:
        """Edit the board's message, or send it again if it's gone."""
        Channel = guild.get_channel(doc["channel"])
        if not isinstance(Channel, discord.TextChannel):
            return False
        Embed = await self.BoardEmbed(guild)
        if doc.get("message"):
            try:
                Msg = Channel.get_partial_message(doc["message"])
                await Msg.edit(embed=Embed, allowed_mentions=NONE)
                return True
            except discord.NotFound:
                pass
        Msg = await Channel.send(embed=Embed, allowed_mentions=NONE)
        await self.client.db[BOARDS].update_one({"_id": guild.id}, {"$set": {"message": Msg.id}})
        return True

    async def Seed(self):
        """Guilds with a default channel get their board unless /ticket tablero already set (or removed) one."""
        for GuildID, ChannelID in SEEDS.items():
            if not await self.client.db[BOARDS].find_one({"_id": GuildID}):
                await self.client.db[BOARDS].insert_one({"_id": GuildID, "channel": ChannelID, "message": None, "by": None, "at": time.time()})

    @tasks.loop(minutes=EVERY_MINUTES)
    async def Refresh(self):
        await self.Seed()
        for Doc in await self.client.db[BOARDS].find({"channel": {"$ne": None}}).to_list(length=None):
            Guild = self.client.get_guild(Doc["_id"])
            if not Guild:
                continue
            try:
                await self.Post(Guild, Doc)
            except Exception:
                logger.exception("Ticket board %s", Doc["_id"])

    @Refresh.before_loop
    async def BeforeRefresh(self):
        await self.client.wait_until_ready()

    async def Staff(self, interaction: discord.Interaction) -> bool:
        return IsTicketStaff(interaction.user, [], await Mail().Get(interaction.guild.id))

    async def Activos(self, interaction: discord.Interaction, filtro: str = "todos", panel: str | None = None):
        if not await self.Staff(interaction):
            return await interaction.response.send_message("Esto es solo para el staff.", ephemeral=True)
        await interaction.response.defer(ephemeral=True, thinking=True)
        Open = await self.Open(interaction.guild)
        S = B.Summary(Open, await self.Recent(interaction.guild), Now())
        Shown = B.Filter(Open, filtro, interaction.user.id, panel)
        Title = "🎫 Tickets activos" + {"sin_reclamar": " · sin reclamar", "esperando": " · esperando al staff", "mios": " · los míos"}.get(filtro, "")
        if panel:
            Title += f" · {panel}"
        View = ActivosView(interaction.user.id, B.Pages(Shown), B.SummaryText(S), Title)
        await interaction.followup.send(embed=View.Embed(), view=View if len(View.pages) > 1 else discord.utils.MISSING, ephemeral=True, allowed_mentions=NONE)

    async def Tablero(self, interaction: discord.Interaction, canal: discord.TextChannel | None):
        P = interaction.user.guild_permissions
        if not (P.administrator or P.manage_guild):
            return await interaction.response.send_message("Solo la administración puede colocar el tablero.", ephemeral=True)
        await interaction.response.defer(ephemeral=True, thinking=True)
        Col = self.client.db[BOARDS]
        if canal is None:
            Doc = await Col.find_one({"_id": interaction.guild.id, "channel": {"$ne": None}})
            # Kept as "off" so the default channel doesn't bring it back.
            await Col.replace_one({"_id": interaction.guild.id}, {"_id": interaction.guild.id, "channel": None, "message": None, "by": interaction.user.id, "at": time.time()}, upsert=True)
            if Doc and Doc.get("message"):
                Old = interaction.guild.get_channel(Doc["channel"])
                if Old:
                    try:
                        await Old.get_partial_message(Doc["message"]).delete()
                    except discord.HTTPException:
                        pass
            return await interaction.followup.send("Tablero quitado." if Doc else "No había tablero.", ephemeral=True)
        Old = await Col.find_one({"_id": interaction.guild.id})
        if Old and Old.get("channel") != canal.id and Old.get("message"):
            Prev = interaction.guild.get_channel(Old["channel"])
            if Prev:
                try:
                    await Prev.get_partial_message(Old["message"]).delete()
                except discord.HTTPException:
                    pass
        Doc = {"_id": interaction.guild.id, "channel": canal.id, "message": Old.get("message") if Old and Old.get("channel") == canal.id else None, "by": interaction.user.id, "at": time.time()}
        await Col.replace_one({"_id": interaction.guild.id}, Doc, upsert=True)
        Ok = await self.Post(interaction.guild, Doc)
        await interaction.followup.send(f"Tablero en {canal.mention}: se edita solo cada {EVERY_MINUTES} minutos." if Ok else "No pude escribir en ese canal.", ephemeral=True)


async def setup(client: commands.Bot):
    await client.add_cog(TicketBoard(client))
