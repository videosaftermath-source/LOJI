"""/credencial: the staff access card (see core/credentials.py and core/credential_card.py)."""

import asyncio
import io
import logging

import discord
from discord import app_commands, ui
from discord.ext import commands

from core import credential_card as CC
from core import credentials as CR
from core.community import Store

logger = logging.getLogger(__name__)
LOJI_RED = discord.Color.from_rgb(150, 12, 18)
_icons: dict[int, tuple[str, bytes]] = {}  # guild -> (icon key, bytes)
EMOJIS: dict[str, str] = {}  # "1".."5", "omni" -> the bot's blank-card emoji (cred_<level>), filled once ready


def EmojiFor(level) -> str:
    return EMOJIS.get(str(level), "🪪")


async def LevelText(member: discord.Member) -> str | None:
    """'<card emoji> Nivel 3' (or 'Omni') for the member, or None if they have no card."""
    try:
        S = await Settings(member.guild.id)
    except Exception:
        return None
    if not S.get("enabled"):
        return None
    Level = CR.Level({R.id for R in member.roles}, member.id, S)
    if Level is None:
        return None
    return f"{EmojiFor(Level)} " + ("**Omni**" if Level == "omni" else f"**Nivel {Level}**")


async def Settings(guild_id: int) -> dict:
    return CR.Effective(guild_id, (await Store().Get(guild_id))["credentials"])


async def Icon(guild: discord.Guild) -> bytes | None:
    if not guild.icon:
        return None
    Cached = _icons.get(guild.id)
    if Cached and Cached[0] == guild.icon.key:
        return Cached[1]
    try:
        Data = await guild.icon.with_size(256).with_static_format("png").read()
    except discord.HTTPException:
        return None
    _icons[guild.id] = (guild.icon.key, Data)
    return Data


async def CanConfigure(member: discord.Member) -> bool:
    from cogs.Modules.applications import Settings as AppSettings
    from core import applications as A

    if member.guild_permissions.administrator:
        return True
    return A.IsReviewer({R.id for R in member.roles}, await AppSettings(member.guild.id))


async def CardFile(member: discord.Member, s: dict) -> tuple[discord.File | None, object]:
    Level = CR.Level({R.id for R in member.roles}, member.id, s)
    if Level is None:
        return None, None
    Role = CR.TitleRole(member.roles, s)
    Title = CC.CleanTitle(Role.name) if Role else "STAFF"
    Data = await asyncio.to_thread(CC.Draw, Level, Title, member.display_name, member.id, await Icon(member.guild))
    return discord.File(io.BytesIO(Data), filename="credencial.png"), Level


class RubricButton(ui.DynamicItem[ui.Button], template=r"cred:rubric:(?P<level>omni|[1-5])"):
    def __init__(self, level: str):
        Label = "Permisos de la tarjeta Omni" if level == "omni" else f"Permisos del nivel {level}"
        super().__init__(ui.Button(label=Label, emoji="📋", style=discord.ButtonStyle.grey, custom_id=f"cred:rubric:{level}"))
        self.level = level

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["level"])

    async def callback(self, interaction: discord.Interaction):
        S = await Settings(interaction.guild.id)
        Title = "📋 Tarjeta Omni" if self.level == "omni" else f"📋 Nivel {self.level}"
        Lines = [CR.Rubric(S, self.level)]
        if self.level != "omni":
            Roles = [interaction.guild.get_role(I) for I in S["levels"].get(self.level, [])]
            Names = ", ".join(R.mention for R in Roles if R)
            if Names:
                Lines.append(f"-# Roles de este nivel: {Names}")
        await interaction.response.send_message(embed=discord.Embed(title=Title, description="\n".join(Lines), color=LOJI_RED), ephemeral=True)


class Credentials(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client

    async def cog_load(self):
        self.client.add_dynamic_items(RubricButton)

    @commands.Cog.listener()
    async def on_ready(self):
        try:
            for E in await self.client.fetch_application_emojis():
                if E.name.startswith("cred_"):
                    EMOJIS[E.name[5:]] = str(E)
        except Exception as e:
            logger.warning(f"[Credentials] Couldn't load the card emojis: {e!r}")

    credencial = app_commands.Group(name="credencial", description="Tarjetas de acceso del staff", guild_only=True)

    @credencial.command(name="ver", description="La tarjeta de acceso de un miembro del staff (o la tuya)")
    async def ver(self, interaction: discord.Interaction, usuario: discord.Member | None = None):
        Member = usuario or interaction.user
        S = await Settings(interaction.guild.id)
        if not S["enabled"]:
            return await interaction.response.send_message("Las tarjetas de acceso están desactivadas.", ephemeral=True)
        await interaction.response.defer()
        File, Level = await CardFile(Member, S)
        if not File:
            return await interaction.followup.send(f"**{discord.utils.escape_markdown(Member.display_name)}** no tiene tarjeta de acceso: solo el staff la tiene.")
        View = ui.View(timeout=None)
        View.add_item(RubricButton(str(Level)))
        await interaction.followup.send(file=File, view=View)

    @credencial.command(name="niveles", description="Qué puede hacer cada nivel de acceso")
    async def niveles(self, interaction: discord.Interaction):
        S = await Settings(interaction.guild.id)
        embed = discord.Embed(title="📋 Niveles de acceso", color=LOJI_RED)
        for K in ("1", "2", "3", "4", "5"):
            Roles = " ".join(R.mention for R in (interaction.guild.get_role(I) for I in S["levels"].get(K, [])) if R) or "*sin roles*"
            embed.add_field(name=f"Nivel {K}", value=(CR.Rubric(S, K) + f"\n-# {Roles}")[:1024], inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @credencial.command(name="configurar", description="Roles de cada nivel y qué permite cada uno (Consejo Supremo, Shōgun o admin)")
    async def configurar(self, interaction: discord.Interaction):
        if not await CanConfigure(interaction.user):
            return await interaction.response.send_message("Solo el Consejo Supremo, el Shōgun o la administración.", ephemeral=True)
        await interaction.response.send_message(embed=await PanelEmbed(interaction.guild), view=Panel(interaction.user), ephemeral=True)


async def PanelEmbed(guild: discord.Guild) -> discord.Embed:
    S = await Settings(guild.id)
    embed = discord.Embed(title="🪪 Tarjetas de acceso", color=LOJI_RED,
                          description="Cada nivel lo dan unos roles; cuenta el más alto. El título de la tarjeta es el rol más alto de la persona.")
    for K in ("1", "2", "3", "4", "5"):
        Roles = " ".join(R.mention for R in (guild.get_role(I) for I in S["levels"].get(K, [])) if R) or "*sin roles*"
        embed.add_field(name=f"Nivel {K}", value=Roles[:1024], inline=False)
    embed.add_field(name="Tarjeta Omni", value=" ".join(f"<@{U}>" for U in S["omni"]) or "*nadie*", inline=False)
    return embed


class Panel(ui.View):
    def __init__(self, author):
        super().__init__(timeout=600)
        self.author = author
        Pick = ui.Select(placeholder="Elige un nivel para cambiar sus roles o sus permisos",
                         options=[discord.SelectOption(label=f"Nivel {K}", value=K) for K in "12345"] + [discord.SelectOption(label="Tarjeta Omni (permisos)", value="omni")])
        Pick.callback = self.Pick
        self.add_item(Pick)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.author.id

    async def Pick(self, interaction: discord.Interaction):
        Level = interaction.data["values"][0]
        await interaction.response.send_modal(LevelModal(self.author, Level, await Settings(interaction.guild.id)))


class LevelModal(ui.Modal):
    def __init__(self, author, level: str, s: dict):
        super().__init__(title="Tarjeta Omni" if level == "omni" else f"Nivel {level}")
        self.author, self.level = author, level
        if level == "omni":
            self.people = ui.UserSelect(min_values=0, max_values=5, default_values=[discord.Object(U) for U in s["omni"]])
            self.add_item(ui.Label(text="Quién tiene la tarjeta morada", component=self.people))
        else:
            self.roles = ui.RoleSelect(min_values=0, max_values=10, default_values=[discord.Object(R) for R in s["levels"].get(level, [])])
            self.add_item(ui.Label(text="Roles que dan este nivel", component=self.roles))
        self.text = ui.TextInput(label="Qué puede hacer (vacío = el texto de LOJI)", style=discord.TextStyle.paragraph,
                                 default=CR.Rubric(s, level)[:1000], required=False, max_length=1000)
        self.add_item(self.text)

    async def on_submit(self, interaction: discord.Interaction):
        S = (await Store().Get(interaction.guild.id))["credentials"]
        Changes = {"rubric": {**(S.get("rubric") or {}), self.level: self.text.value.strip()}}
        if self.level == "omni":
            Changes["omni"] = [U.id for U in self.people.values]
        else:
            Changes["levels"] = {**{K: (S.get("levels") or {}).get(K, []) for K in "12345"}, self.level: [R.id for R in self.roles.values]}
            # keep the seeds of the other levels the server hasn't touched yet
            Seeded = CR.Effective(interaction.guild.id, S)["levels"]
            Changes["levels"] = {K: (Changes["levels"][K] if K == self.level or Changes["levels"][K] else Seeded[K]) for K in "12345"}
        await Store().Set(interaction.guild.id, "credentials", Changes)
        await interaction.response.edit_message(embed=await PanelEmbed(interaction.guild), view=Panel(self.author))


async def setup(client: commands.Bot) -> None:
    await client.add_cog(Credentials(client))
