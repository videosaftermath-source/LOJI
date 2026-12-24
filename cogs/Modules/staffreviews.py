"""Weekly staff reviews (see core/staff/reviews.py) and /avatar (boosters and VIP tiers).

The /gestion subcommands live in cogs/Modules/staffmanagement.py (the group is there) and call into this cog.
"""

import logging
from datetime import timedelta

import discord
from discord import app_commands, ui
from discord.ext import commands, tasks

from core.community import Store
from core.staff import reviews as R

logger = logging.getLogger(__name__)
LOJI_RED = discord.Color.from_rgb(150, 12, 18)


def Db():
    from core.db import db

    return db


def Now():
    from core.weekly import Now as N

    return N()


async def Config(guild_id: int) -> tuple[dict, float]:
    C = await Store().Get(guild_id)
    return C["staffreviews"], float(C["levels"].get("utc_offset") or 0)


async def CanAssign(member: discord.Member) -> bool:
    """Consejo Supremo / Shogun (the application reviewers) or an admin."""
    from cogs.Modules.applications import Settings
    from core import applications as A

    if getattr(member.guild_permissions, "administrator", False):
        return True
    return A.IsReviewer({X.id for X in member.roles}, await Settings(member.guild.id))


async def MyHelpers(guild_id: int, supervisor: int) -> list[int]:
    return [D["helper"] for D in await Db()[R.ASSIGN].find({"guild_id": guild_id, "supervisor": supervisor}).sort("at", 1).to_list(length=50)]


class Reviews(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
        self.Loop.start()

    def cog_unload(self):
        self.Loop.cancel()

    # ----- assignments -----

    async def Assign(self, interaction: discord.Interaction, supervisor: discord.Member, helpers: list[discord.Member]):
        if not await CanAssign(interaction.user):
            return await interaction.response.send_message("Solo el **Consejo Supremo**, el **Shogun** o la administración asignan helpers.", ephemeral=True)
        Added, Moved = [], []
        for H in helpers:
            if H.bot or H.id == supervisor.id:
                continue
            Old = await Db()[R.ASSIGN].find_one({"guild_id": interaction.guild.id, "helper": H.id})
            if Old and Old["supervisor"] == supervisor.id:
                continue
            # A helper has one supervisor: assigning them again moves them.
            await Db()[R.ASSIGN].update_one({"guild_id": interaction.guild.id, "helper": H.id},
                                            {"$set": {"supervisor": supervisor.id, "by": interaction.user.id, "at": Now()}}, upsert=True)
            (Moved if Old else Added).append(H.mention + (f" (antes con <@{Old['supervisor']}>)" if Old else ""))
        Total = len(await MyHelpers(interaction.guild.id, supervisor.id))
        Text = f"✅ {supervisor.mention} ahora tiene **{Total}** helper{'s' if Total != 1 else ''} a cargo."
        if Added:
            Text += "\nAñadidos: " + ", ".join(Added)
        if Moved:
            Text += "\nCambiados de supervisor: " + ", ".join(Moved)
        await interaction.response.send_message(Text, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    async def Unassign(self, interaction: discord.Interaction, helper: discord.User):
        if not await CanAssign(interaction.user):
            return await interaction.response.send_message("Solo el **Consejo Supremo**, el **Shogun** o la administración quitan asignaciones.", ephemeral=True)
        Old = await Db()[R.ASSIGN].find_one_and_delete({"guild_id": interaction.guild.id, "helper": helper.id})
        await interaction.response.send_message(f"🗑️ {helper.mention} ya no está a cargo de <@{Old['supervisor']}>." if Old else f"{helper.mention} no tenía supervisor.",
                                                ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    async def List(self, interaction: discord.Interaction):
        Docs = await Db()[R.ASSIGN].find({"guild_id": interaction.guild.id}).sort("at", 1).to_list(length=500)
        S, Offset = await Config(interaction.guild.id)
        Week, Close = R.Week(Now(), S, Offset)
        Notes = await Db()[R.NOTES].find({"guild_id": interaction.guild.id, "week": Week}).to_list(length=1000)
        Done = {(N["supervisor"], N["helper"]) for N in Notes}
        By: dict[int, list[str]] = {}
        for D in Docs:
            By.setdefault(D["supervisor"], []).append(("✅ " if (D["supervisor"], D["helper"]) in Done else "⏳ ") + f"<@{D['helper']}>")
        embed = discord.Embed(title="👥 Helpers a cargo", color=LOJI_RED,
                              description=f"La semana cierra {discord.utils.format_dt(Close, 'R')} · ✅ ya comentado · ⏳ pendiente" if By else "Nadie tiene helpers asignados todavía. `/gestion asignar`.")
        for Sup, Lines in list(By.items())[:25]:
            M = interaction.guild.get_member(Sup)
            embed.add_field(name=M.display_name if M else str(Sup), value=" ".join(Lines)[:1024], inline=False)
        Channel = interaction.guild.get_channel(S.get("channel") or 0)
        embed.set_footer(text=f"Los comentarios se publican al cerrar la semana en #{Channel.name}" if Channel else "Falta el canal: /gestion canal")
        await interaction.response.send_message(embed=embed, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    async def SetChannel(self, interaction: discord.Interaction, channel: discord.TextChannel):
        if not await CanAssign(interaction.user):
            return await interaction.response.send_message("Solo el **Consejo Supremo**, el **Shogun** o la administración.", ephemeral=True)
        S, Offset = await Config(interaction.guild.id)
        _, Close = R.Week(Now(), S, Offset)
        await Store().Set(interaction.guild.id, "staffreviews", {"channel": channel.id, "next_close": Close})
        await interaction.response.send_message(f"✅ Los comentarios de cada semana se publicarán en {channel.mention}. La próxima, {discord.utils.format_dt(Close, 'F')}.", ephemeral=True)

    # ----- the week's comments -----

    async def Open(self, interaction: discord.Interaction, note: str | None = None):
        Helpers = await MyHelpers(interaction.guild.id, interaction.user.id)
        if not Helpers:
            return await interaction.response.send_message("No tienes helpers a cargo. Te los asigna el Consejo Supremo o el Shogun con `/gestion asignar`.", ephemeral=True)
        S, Offset = await Config(interaction.guild.id)
        Week, Close = R.Week(Now(), S, Offset)
        Notes = {N["helper"]: N for N in await Db()[R.NOTES].find({"guild_id": interaction.guild.id, "week": Week, "supervisor": interaction.user.id}).to_list(length=100)}
        embed = discord.Embed(title="📝 Comentarios de esta semana", color=LOJI_RED,
                              description=f"Escribe un comentario sobre cada helper a tu cargo. Se publican al cerrar la semana, {discord.utils.format_dt(Close, 'R')}.\n"
                                          "Puedes cambiarlo las veces que quieras hasta entonces.")
        for H in Helpers[:25]:
            M = interaction.guild.get_member(H)
            N = Notes.get(H)
            embed.add_field(name=("✅ " if N else "⏳ ") + (M.display_name if M else str(H)), value=(N["text"][:300] + ("…" if len(N["text"]) > 300 else "")) if N else "*Sin comentario todavía*", inline=False)
        View = WeekPanel(interaction.user, [(H, interaction.guild.get_member(H)) for H in Helpers], self)
        if interaction.type == discord.InteractionType.modal_submit and interaction.message:
            return await interaction.response.edit_message(content=note, embed=embed, view=View)
        await interaction.response.send_message(content=note, embed=embed, view=View, ephemeral=True)

    async def Save(self, interaction: discord.Interaction, helper: int, text: str):
        if helper not in await MyHelpers(interaction.guild.id, interaction.user.id):
            return await interaction.response.send_message("Ese helper ya no está a tu cargo.", ephemeral=True)
        S, Offset = await Config(interaction.guild.id)
        Week, Close = R.Week(Now(), S, Offset)
        if not S.get("next_close"):
            await Store().Set(interaction.guild.id, "staffreviews", {"next_close": Close})
        Text = R.CleanText(text)
        Key = {"guild_id": interaction.guild.id, "week": Week, "supervisor": interaction.user.id, "helper": helper}
        if Text:
            await Db()[R.NOTES].update_one(Key, {"$set": {"text": Text, "at": Now()}}, upsert=True)
        else:
            await Db()[R.NOTES].delete_one(Key)
        await self.Open(interaction, "✅ Guardado." if Text else "🗑️ Comentario borrado.")

    # ----- the close -----

    @tasks.loop(minutes=5)
    async def Loop(self):
        for Guild in self.client.guilds:
            try:
                await self.Check(Guild)
            except Exception as e:
                logger.warning(f"[StaffReviews] Check failed in {Guild.id}: {e!r}")

    @Loop.before_loop
    async def BeforeLoop(self):
        await self.client.wait_until_ready()

    async def Check(self, guild: discord.Guild):
        S, Offset = await Config(guild.id)
        if not S.get("channel") or not S.get("next_close"):
            return
        Now_ = Now()
        if R.RemindNow(Now_, S):
            await Store().Set(guild.id, "staffreviews", {"reminded": R.WeekId(R.Aware(S["next_close"]))})
            await self.Remind(guild, S)
        if R.Due(Now_, S):
            await self.Close(guild, S, Offset)

    async def Data(self, guild_id: int, week: str):
        Assign = await Db()[R.ASSIGN].find({"guild_id": guild_id}).sort("at", 1).to_list(length=500)
        Notes = await Db()[R.NOTES].find({"guild_id": guild_id, "week": week}).sort("at", 1).to_list(length=1000)
        return Assign, Notes

    async def Remind(self, guild: discord.Guild, s: dict):
        Week = R.WeekId(R.Aware(s["next_close"]))
        Assign, Notes = await self.Data(guild.id, Week)
        for Sup, Helpers in R.Pending(Assign, Notes).items():
            M = guild.get_member(Sup)
            if not M:
                continue
            try:
                await M.send(f"⏳ Te faltan los comentarios de esta semana sobre {len(Helpers)} helper{'s' if len(Helpers) != 1 else ''} "
                             f"({', '.join(guild.get_member(H).display_name if guild.get_member(H) else str(H) for H in Helpers)}). "
                             f"La semana cierra {discord.utils.format_dt(R.Aware(s['next_close']), 'R')}: usa `/gestion semana` en **{guild.name}**.")
            except discord.HTTPException:
                pass

    async def Close(self, guild: discord.Guild, s: dict, offset: float) -> int:
        Close = R.Aware(s["next_close"])
        Week = R.WeekId(Close)
        Assign, Notes = await self.Data(guild.id, Week)
        New = R.NextClose(Close + timedelta(minutes=1), s, offset)
        await Store().Set(guild.id, "staffreviews", {"next_close": New})
        Channel = guild.get_channel(s.get("channel") or 0)
        Report = R.Report(Assign, Notes)
        if not Channel or not Report:
            return 0
        Start = Close - timedelta(days=7)
        Header = discord.Embed(title="📋 Comentarios del staff de la semana", color=LOJI_RED,
                               description=f"Del {discord.utils.format_dt(Start, 'd')} al {discord.utils.format_dt(Close, 'd')} · "
                                           f"**{len(Notes)}** comentario{'s' if len(Notes) != 1 else ''}")
        Embeds = [Header]
        for Sup, Rows in Report.items():
            M = guild.get_member(Sup)
            E = discord.Embed(color=LOJI_RED)
            E.set_author(name=f"Supervisa: {M.display_name if M else Sup}", icon_url=M.display_avatar.url if M else None)
            for Helper, Text in Rows[:25]:
                H = guild.get_member(Helper)
                E.add_field(name=H.display_name if H else str(Helper), value=(Text or "⚠️ *Sin comentario esta semana*")[:1024], inline=False)
            Embeds.append(E)
        Sent = 0
        for I in range(0, len(Embeds), 10):
            try:
                await Channel.send(embeds=Embeds[I:I + 10], allowed_mentions=discord.AllowedMentions.none())
                Sent += 1
            except discord.HTTPException as e:
                logger.warning(f"[StaffReviews] Couldn't post in {guild.id}: {e}")
        return Sent

    # ----- /avatar -----

    @app_commands.command(name="avatar", description="El avatar de alguien (boosters, VIP, tag o vanity y staff)")
    @app_commands.describe(usuario="De quién", usuario2="Otro más (opcional)", usuario3="Otro más (opcional)")
    @app_commands.guild_only()
    async def avatar(self, interaction: discord.Interaction, usuario: discord.Member, usuario2: discord.Member | None = None, usuario3: discord.Member | None = None):
        Me = interaction.user
        if not await CanAvatar(Me):
            return await interaction.response.send_message("💎 `/avatar` es para quienes **boostean**, los **VIP** (Ícono, Estrella y Leyenda), "
                                                           "quienes llevan nuestro **tag o vanity** y el **staff**.", ephemeral=True)
        Embeds = []
        People = {X.id: X for X in (usuario, usuario2, usuario3) if X}  # the same person twice shows once
        for M in People.values():
            Global = (M.avatar or M.default_avatar).with_size(1024)
            E = discord.Embed(color=M.color if M.color.value else LOJI_RED, title=M.display_name, url=Global.url)
            E.set_image(url=Global.url)
            Links = f"[Descargar]({Global.url})"
            if M.guild_avatar:
                Server = M.guild_avatar.with_size(1024)
                E.set_image(url=Server.url)
                E.set_thumbnail(url=Global.url)
                Links = f"[Avatar del servidor]({Server.url}) · [Avatar normal]({Global.url})"
            E.description = Links
            Embeds.append(E)
        await interaction.response.send_message(embeds=Embeds, allowed_mentions=discord.AllowedMentions.none())


async def CanAvatar(member) -> bool:
    """Boosters, VIP tiers, supporters (tag or vanity), staff and admins."""
    from cogs.Modules.Community.icons import IsBooster
    from core import vip
    from core.supporters import IsSupporter

    if IsBooster(member) or vip.MemberTier(member) or IsSupporter(member.guild.id, member.id):
        return True
    if getattr(member.guild_permissions, "administrator", False):
        return True
    try:
        from core.mail.config import IsStaff, Mail

        return IsStaff(member, await Mail().Get(member.guild.id))
    except Exception:
        return False


class WeekPanel(ui.View):
    def __init__(self, author, helpers: list, cog: Reviews):
        super().__init__(timeout=900)
        self.author, self.cog = author, cog
        Pick = ui.Select(placeholder="Elige un helper para escribir su comentario",
                         options=[discord.SelectOption(label=(M.display_name if M else str(H))[:100], value=str(H)) for H, M in helpers[:25]])
        Pick.callback = self.Pick
        self.add_item(Pick)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.author.id

    async def Pick(self, interaction: discord.Interaction):
        Helper = int(interaction.data["values"][0])
        S, Offset = await Config(interaction.guild.id)
        Week, _ = R.Week(Now(), S, Offset)
        Old = await Db()[R.NOTES].find_one({"guild_id": interaction.guild.id, "week": Week, "supervisor": interaction.user.id, "helper": Helper})
        M = interaction.guild.get_member(Helper)
        await interaction.response.send_modal(CommentModal(self.cog, Helper, M.display_name if M else str(Helper), (Old or {}).get("text", "")))


class CommentModal(ui.Modal):
    def __init__(self, cog: Reviews, helper: int, name: str, current: str):
        super().__init__(title=f"Comentario: {name}"[:45])
        self.cog, self.helper = cog, helper
        self.text = ui.TextInput(label="Cómo fue su semana (vacío = borrar)", style=discord.TextStyle.paragraph, default=current or None,
                                 required=False, max_length=R.TEXT_MAX)
        self.add_item(self.text)

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.Save(interaction, self.helper, self.text.value)


async def setup(client: commands.Bot) -> None:
    await client.add_cog(Reviews(client))
