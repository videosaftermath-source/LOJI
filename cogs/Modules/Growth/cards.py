"""
Rank cards (core/rank_card.py): /rank shows them; /tarjeta fondo picks one of the server's
banners; /tarjeta subir (with the server tag, boosting, or a VIP tier) sends your own banner to staff, who approve or
reject it. Without any of those, the card goes back to your last server banner (your own one comes back with them).
"""

import asyncio
import io
import logging

import discord
from discord import app_commands, ui
from discord.ext import commands

from core import levels as L
from core import rank_card as R
from core.community import Store

logger = logging.getLogger(__name__)
LOJI_RED = discord.Color.from_rgb(150, 12, 18)
NONE = discord.AllowedMentions.none()
CARDS = "profile_cards"  # "<guild>:<user>" -> {"banner", "preset", "custom", "pending", "pending_at"}
MAX_UPLOAD = 8 * 1024 * 1024


def Db():
    from core.db import db

    return db


def Key(guild_id: int, user_id: int) -> str:
    return f"{guild_id}:{user_id}"


def HasTag(member) -> bool:
    from core.supporters import HasTag as Tag

    return Tag(member, member.guild.id)


def CanCustom(member) -> bool:
    """Who can use their own banner: the server tag, boosters, and the VIP tiers (Ícono, Estrella, Leyenda)."""
    from cogs.Modules.Community.icons import IsBooster
    from core import vip

    return HasTag(member) or IsBooster(member) or bool(vip.MemberTier(member))


CUSTOM_WHO = "el **tag** del servidor, **boosters** y los tiers **Ícono, Estrella y Leyenda**"


def Staff(member: discord.Member) -> bool:
    P = member.guild_permissions
    return P.administrator or P.manage_guild or P.manage_messages


async def Background(member: discord.Member, doc: dict | None, override: bytes | None = None):
    """The card's background: an upload being previewed, their own banner (if they still can), or a server banner."""
    from PIL import Image

    if override:
        return Image.open(io.BytesIO(override)).convert("RGB")
    Doc = doc or {}
    if Doc.get("banner") == "custom" and Doc.get("custom") and CanCustom(member):
        return Image.open(io.BytesIO(bytes(Doc["custom"]))).convert("RGB")
    Preset = Doc.get("banner") if Doc.get("banner") in R.NAMES else Doc.get("preset")
    return R.BannerImage(Preset if Preset in R.NAMES else R.DEFAULT_BANNER)


async def CardFile(member: discord.Member, override: bytes | None = None, banner: str | None = None) -> discord.File:
    """The member's rank card as a file to send. `override`: an uploaded banner; `banner`: a server banner to preview."""
    Guild = member.guild
    S = (await Store().Get(Guild.id))["levels"]
    Doc = await Db()[L.LEVELS].find_one({"_id": Key(Guild.id, member.id)}) or {}
    Points = int(Doc.get("xp") or 0)
    Rank = await Db()[L.LEVELS].count_documents({"guild_id": Guild.id, "xp": {"$gt": Points}}) + 1 if Points else None
    Got = L.Reached(Points, S)
    Current = Guild.get_role(Got[-1]) if Got else None
    Prev = next((int(X["xp"]) for X in L.Rewards(S) if Current and X["role"] == Current.id), 0)
    Next = L.NextReward(Points, S)
    NextRole = Guild.get_role(Next["role"]) if Next else None
    Era = await Db()[L.TATSU].find_one({"_id": Key(Guild.id, member.id)})
    Card = await Db()[CARDS].find_one({"_id": Key(Guild.id, member.id)})
    if banner:
        Back = R.BannerImage(banner)
    else:
        Back = await Background(member, Card, override)
    try:
        Avatar = await member.display_avatar.replace(size=256, static_format="png").read()
    except (discord.HTTPException, ValueError):
        Avatar = None
    from core import profile_extras as PX

    Chosen = PX.CardColor(Card)
    Color = PX.Rgb(Chosen) if Chosen is not None else Current.colour.to_rgb() if Current and Current.colour.value else None
    Data = await asyncio.to_thread(
        R.Draw, Back, Avatar, member.display_name, Rank, Points, Prev, NextRole.name if NextRole else None,
        int(Next["xp"]) if NextRole else None, Current.name if Current else None, Color,
        (int(Era["rank"]), int(Era["score"])) if Era else None, S.get("display_name") or Guild.name,
    )
    return discord.File(io.BytesIO(Data), filename="tarjeta.webp")


TIER_COLORS = {"icono": (187, 168, 150), "estrella": (227, 197, 103), "leyenda": (196, 30, 40)}
BIO_MAX = 120


def CleanBio(text: str | None) -> str | None:
    """One line, no mentions or links (it's shown on a public card)."""
    import re

    Text = re.sub(r"<[@#][!&]?\d+>|https?://\S+|discord\.gg/\S+|@(everyone|here)", "", text or "")
    Text = " ".join(Text.split())[:BIO_MAX]
    return Text or None


async def Badges(member: discord.Member, era: dict | None) -> list[tuple[str, tuple]]:
    from core import vip
    from core.staff.profiles import PROFILES

    Out = []
    if era:
        Out.append((f"Era Tatsu #{era['rank']}", (187, 168, 150)))
    Tier = vip.MemberTier(member)
    if Tier:
        Out.append((vip.TIERS[Tier]["name"], TIER_COLORS[Tier]))
    from cogs.Modules.Community.icons import IsBooster

    if IsBooster(member):  # the boost date or Discord's Server Booster role
        Out.append(("Booster", (244, 127, 255)))
    if HasTag(member):
        Out.append(("Tag", (88, 101, 242)))
    if await Db()[PROFILES].find_one({"guild_id": member.guild.id, "staff": member.id, "active": True}, {"_id": 1}):
        Out.append(("Staff", (230, 126, 34)))
    return Out


async def ProfileImage(member: discord.Member, preview: dict | None = None) -> tuple[bytes, int | None]:
    """The profile card as WEBP bytes, and its color (theirs, or their rank role's) for the embed.
    preview: unsaved changes to draw instead ({bio, banner, color}), for the website's live preview."""
    from core import profile_extras as PX
    from core.economy.constants import USERS

    Guild = member.guild
    S = (await Store().Get(Guild.id))["levels"]
    Doc = await Db()[L.LEVELS].find_one({"_id": Key(Guild.id, member.id)}) or {}
    Points = int(Doc.get("xp") or 0)
    Rank = await Db()[L.LEVELS].count_documents({"guild_id": Guild.id, "xp": {"$gt": Points}}) + 1 if Points else None
    Got = L.Reached(Points, S)
    Current = Guild.get_role(Got[-1]) if Got else None
    Next = L.NextReward(Points, S)
    NextRole = Guild.get_role(Next["role"]) if Next else None
    Era = await Db()[L.TATSU].find_one({"_id": Key(Guild.id, member.id)})
    Card = await Db()[CARDS].find_one({"_id": Key(Guild.id, member.id)}) or {}
    if preview:
        Card = {**Card, **preview}
    Account = await Db()[USERS].find_one({"guild_id": Guild.id, "user_id": member.id}, {"balance": 1})
    try:
        Avatar = await member.display_avatar.replace(size=256, static_format="png").read()
    except (discord.HTTPException, ValueError):
        Avatar = None
    Chosen = PX.CardColor(Card)
    Color = PX.Rgb(Chosen) if Chosen is not None else Current.colour.to_rgb() if Current and Current.colour.value else None
    try:
        from cogs.Modules.Growth import medals as MG

        Medals = await MG.FeaturedIcons(member, await MG.Check(member))
    except Exception:
        logger.exception("[Cards] Could not draw the medals")
        Medals = []
    try:
        from core.city import figure as FG

        Figure = await FG.Load(Db(), member, await Store().Get(Guild.id))
    except Exception:
        logger.exception("[Cards] Could not draw the city avatar")
        Figure = None
    Data = await asyncio.to_thread(
        R.DrawProfile, await Background(member, Card), Avatar, member.display_name, Card.get("bio"),
        Current.name if Current else None, Color, Rank, Points, NextRole.name if NextRole else None,
        int(Next["xp"]) if NextRole else None, int(Card.get("karma") or 0), int(Account["balance"]) if Account else None,
        await Badges(member, Era), S.get("display_name") or Guild.name, Medals, Figure,
    )
    return Data, (Chosen if Chosen is not None else Current.colour.value if Color else None)


async def ProfileFile(member: discord.Member) -> tuple[discord.File, int | None]:
    """The profile card (and its accent color, for the embed)."""
    Data, Color = await ProfileImage(member)
    return discord.File(io.BytesIO(Data), filename="perfil.webp"), Color


def Site() -> str | None:
    import os

    Url = (os.getenv("WEB_PUBLIC_URL") or "").strip().rstrip("/")
    return Url or None


async def HouseOf(member: discord.Member) -> dict | None:
    try:
        from core.city.service import Service as CityService
        from core.web.city import WebCity

        return await WebCity(CityService(), lambda: member.guild, Store().Get, None).House(member.guild.id, member.id)
    except Exception:
        logger.exception("[Cards] Could not read the house")
        return None


def Thousands(n: int) -> str:
    return f"{n:,}".replace(",", ".")


async def ProfileExtras(member: discord.Member) -> tuple[list[str], ui.View | None]:
    """What /perfil adds under the card: where they are (or when they were last seen), their song and their records,
    and link buttons to their profile on the website and their house."""
    from core import profile_extras as PX

    G, Lines = member.guild.id, []
    Status = await PX.SeenFor(Db()).Status(G, member.id)
    if Status["now"]:
        Lines.append(f"🟢 **{Status['now']}** ahora mismo")
    elif Status["seen"]:
        from datetime import datetime

        Lines.append(f"Visto por última vez <t:{int(datetime.fromisoformat(Status['seen']).timestamp())}:R>")
    Card = await Db()[CARDS].find_one({"_id": Key(G, member.id)}, {"song": 1}) or {}
    Song = PX.PublicSong(Card.get("song"))
    if Song:
        Title = discord.utils.escape_markdown((Song.get("title") or "Su canción").replace("]", ")").replace("[", "("))
        Lines.append(f"🎵 [{Title}]({Song['url']})")
    Records = await PX.Records(Db(), G, member.id)
    if Records:
        Lines.append("🏆 " + " · ".join(f"{'👑 ' if R_['top'] else ''}{R_['name']} **{Thousands(R_['value'])}** (#{R_['rank']})" for R_ in Records))
    Url = Site()
    if not Url:
        return Lines, None
    View = ui.View(timeout=None)
    View.add_item(ui.Button(label="Ver en la web", url=f"{Url}/perfil/{member.id}", emoji="🌐"))
    House = await HouseOf(member)
    if House:
        Path = f"/ciudad/casa/{House['id']}" if House.get("special") else f"/ciudad?parcela={House['id']}"
        View.add_item(ui.Button(label="Visitar su casa", url=f"{Url}{Path}", emoji="🏠"))
    if Status["go"]:
        View.add_item(ui.Button(label="Ir a donde está", url=f"{Url}{Status['go']}", emoji="🟢"))
    return Lines, View


# ---------------- choosing the featured medals ----------------


class MedalPicker(ui.View):
    def __init__(self, author: discord.Member, options: list):
        super().__init__(timeout=300)
        from core import medals as MD

        self.author = author
        Pick = ui.Select(placeholder="Tus medallas destacadas", min_values=0, max_values=min(MD.FEATURED, len(options)), options=options)
        Pick.callback = self.Chosen
        self.pick = Pick
        self.add_item(Pick)

    async def Chosen(self, interaction: discord.Interaction):
        from cogs.Modules.Growth import medals as MG

        if interaction.user.id != self.author.id:
            return await interaction.response.send_message("Esto no es tuyo.", ephemeral=True)
        Staff = [R_.id for R_ in await MG.StaffMedals(self.author)]
        try:
            Done = await MG.Service().SetFeatured(self.author, self.pick.values, Staff)
        except ValueError as e:
            return await interaction.response.send_message(str(e), ephemeral=True)
        await interaction.response.edit_message(
            content=f"✅ Listo: {len(Done)} medalla{'s' if len(Done) != 1 else ''} en tu `/perfil`." if Done else "Quitadas tus medallas destacadas.", view=None)


# ---------------- choosing a server banner ----------------


class BannerPicker(ui.View):
    def __init__(self, author: discord.Member, has_custom: bool):
        super().__init__(timeout=600)
        self.author = author
        Options = [discord.SelectOption(label=f"{I:02d} · {Name}", value=Id) for I, (Id, Name) in enumerate(R.BANNER_LIST, 1)]
        if has_custom:
            Options.insert(0, discord.SelectOption(label="Mi banner propio", value="custom", description="El que te aprobó el staff"))
        Pick = ui.Select(placeholder="Elige tu fondo", options=Options[:25])
        Pick.callback = self.Choose
        self.add_item(Pick)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.author.id

    async def Choose(self, interaction: discord.Interaction):
        Value = interaction.data["values"][0]
        Member = interaction.user
        Changes = {"banner": Value, "guild_id": Member.guild.id, "user_id": Member.id}
        if Value in R.NAMES:
            Changes["preset"] = Value
        elif not CanCustom(Member):
            return await interaction.response.send_message(f"Tu banner propio es para {CUSTOM_WHO}.", ephemeral=True)
        await interaction.response.defer()
        await Db()[CARDS].update_one({"_id": Key(Member.guild.id, Member.id)}, {"$set": Changes}, upsert=True)
        File = await CardFile(Member)
        Name = "tu banner propio" if Value == "custom" else R.NAMES[Value]
        await interaction.edit_original_response(content=f"Listo: ahora usas **{Name}**.", attachments=[File], view=self)


# ---------------- uploading your own (tag, boosters, VIP) ----------------


class SendForReview(ui.View):
    def __init__(self, cog, author: discord.Member, data: bytes):
        super().__init__(timeout=600)
        self.cog, self.author, self.data = cog, author, data

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.author.id

    @ui.button(label="Enviar al staff", style=discord.ButtonStyle.green)
    async def Send(self, interaction: discord.Interaction, _):
        await interaction.response.defer()
        Note = await self.cog.Submit(self.author, self.data)
        self.stop()
        await interaction.edit_original_response(content=Note, attachments=[], view=None)

    @ui.button(label="Cancelar", style=discord.ButtonStyle.grey)
    async def Cancel(self, interaction: discord.Interaction, _):
        self.stop()
        await interaction.response.edit_message(content="Cancelado.", attachments=[], view=None)


class ReviewButton(ui.DynamicItem[ui.Button], template=r"pban:(?P<act>ok|no):(?P<user>\d{15,21})"):
    def __init__(self, act: str, user_id: int):
        Label, Style = ("Aprobar", discord.ButtonStyle.green) if act == "ok" else ("Rechazar", discord.ButtonStyle.red)
        super().__init__(ui.Button(label=Label, style=Style, custom_id=f"pban:{act}:{user_id}"))
        self.act, self.user_id = act, int(user_id)

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["act"], int(match["user"]))

    async def callback(self, interaction: discord.Interaction):
        if not Staff(interaction.user):
            return await interaction.response.send_message("Solo el staff revisa banners.", ephemeral=True)
        if self.act == "ok":
            await Review(interaction, self.user_id, True, None)
        else:
            await interaction.response.send_modal(RejectModal(self.user_id))


class RejectModal(ui.Modal, title="Rechazar banner"):
    def __init__(self, user_id: int):
        super().__init__()
        self.user_id = user_id
        self.reason = ui.TextInput(label="Motivo (se lo digo por MD; opcional)", max_length=300, required=False, style=discord.TextStyle.paragraph)
        self.add_item(self.reason)

    async def on_submit(self, interaction: discord.Interaction):
        await Review(interaction, self.user_id, False, self.reason.value.strip() or None)


async def Review(interaction: discord.Interaction, user_id: int, approve: bool, reason: str | None):
    Guild = interaction.guild
    Doc = await Db()[CARDS].find_one_and_update({"_id": Key(Guild.id, user_id), "pending": {"$ne": None}},
                                                {"$set": {"pending": None, "reviewed_by": interaction.user.id}})
    if not Doc:
        return await interaction.response.send_message("Este banner ya se revisó (o lo reemplazó por otro).", ephemeral=True)
    if approve:
        await Db()[CARDS].update_one({"_id": Doc["_id"]}, {"$set": {"custom": Doc["pending"], "banner": "custom"}})
    embed = interaction.message.embeds[0] if interaction.message and interaction.message.embeds else discord.Embed()
    embed.color = discord.Color.green() if approve else discord.Color.dark_grey()
    embed.add_field(name="Revisión", value=("Aprobado" if approve else "Rechazado") + f" por {interaction.user.mention}" + (f"\n{reason}" if reason else ""), inline=False)
    if interaction.response.is_done():
        await interaction.message.edit(embed=embed, view=None)
    else:
        await interaction.response.edit_message(embed=embed, view=None)
    Member = Guild.get_member(user_id)
    if Member:
        Text = ("Tu banner fue **aprobado**: ya sale en tu tarjeta (mientras tengas el tag, boostees o tengas un tier VIP)." if approve
                else "Tu banner fue **rechazado**." + (f"\nMotivo: {reason}" if reason else "") + "\nPuedes subir otro con `/tarjeta subir`.")
        try:
            await Member.send(f"**{Guild.name}** · {Text}")
        except discord.HTTPException:
            pass


# ---------------- the cog ----------------


class ProfileCards(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client

    async def cog_load(self):
        self.client.add_dynamic_items(ReviewButton)

    @app_commands.command(name="perfil", description="Tu perfil (o el de otra persona): puntos, puesto, insignias y tu frase")
    @app_commands.guild_only()
    async def perfil(self, interaction: discord.Interaction, miembro: discord.Member | None = None):
        Member = miembro or interaction.user
        await interaction.response.defer()
        File, Color = await ProfileFile(Member)
        Lines, View = await ProfileExtras(Member)
        embed = discord.Embed(color=Color if Color is not None else LOJI_RED, description="\n".join(Lines)[:4000] or None)
        embed.set_image(url="attachment://perfil.webp")
        embed.set_footer(text="Personalízalo: /tarjeta fondo · bio · color · canción · medallas · o en la web")
        await interaction.followup.send(embed=embed, file=File, view=View or discord.utils.MISSING, allowed_mentions=NONE)

    tarjeta = app_commands.Group(name="tarjeta", description="Tu tarjeta y tu perfil: fondo, frase y tu propio banner (tag, boosters y VIP)", guild_only=True)

    @tarjeta.command(name="bio", description="Tu frase del perfil (vacío = quitarla)")
    @app_commands.describe(texto=f"Hasta {BIO_MAX} caracteres, sin enlaces ni menciones")
    async def bio(self, interaction: discord.Interaction, texto: str | None = None):
        Bio = CleanBio(texto)
        await Db()[CARDS].update_one({"_id": Key(interaction.guild.id, interaction.user.id)},
                                     {"$set": {"guild_id": interaction.guild.id, "user_id": interaction.user.id, "bio": Bio}}, upsert=True)
        await interaction.response.send_message(f"Listo, tu frase: *{discord.utils.escape_markdown(Bio)}*" if Bio else "Quitada tu frase.", ephemeral=True, allowed_mentions=NONE)

    @tarjeta.command(name="color", description="El color de tu /perfil (la barra del embed y el de tu tarjeta)")
    @app_commands.describe(color="En hexadecimal, como #c41e28. Vacío: el color de tu rango")
    async def color(self, interaction: discord.Interaction, color: str | None = None):
        from core import profile_extras as PX

        try:
            Value = PX.ParseColor(color)
        except PX.ProfileError as e:
            return await interaction.response.send_message(str(e), ephemeral=True)
        G, U = interaction.guild.id, interaction.user.id
        Change = {"$set": {"guild_id": G, "user_id": U, "color": Value}} if Value is not None else {"$unset": {"color": ""}}
        await Db()[CARDS].update_one({"_id": Key(G, U)}, Change, upsert=True)
        embed = discord.Embed(color=Value if Value is not None else LOJI_RED,
                              description=f"Tu color: **{PX.Hex(Value)}**. Así se ve la barra de tu `/perfil`." if Value is not None
                              else "Tu `/perfil` vuelve a usar el color de tu rango.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @tarjeta.command(name="cancion", description="Pon tu canción en tu perfil: YouTube, Spotify o SoundCloud (cuesta 1000)")
    @app_commands.describe(enlace="El enlace de la canción. Vacío: quitar la tuya (gratis)")
    async def cancion(self, interaction: discord.Interaction, enlace: str | None = None):
        from core import profile_extras as PX
        from core.economy.registry import Eco

        G, U = interaction.guild.id, interaction.user.id
        Songs = PX.Songs(Db(), Eco().economy)
        if not enlace:
            Gone = await Songs.Remove(G, U)
            return await interaction.response.send_message("Quitada tu canción." if Gone else "No tenías canción.", ephemeral=True)
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            R_ = await Songs.Set(G, U, enlace)
        except PX.ProfileError as e:
            return await interaction.followup.send(str(e), ephemeral=True)
        Title = discord.utils.escape_markdown(R_["song"].get("title") or R_["song"]["url"])
        await interaction.followup.send(f"🎵 Tu canción: **{Title}**. Suena en tu perfil de la web y sale en tu `/perfil`.\n"
                                        f"-# Pagaste {Thousands(PX.SONG_PRICE)}. Te quedan {Thousands(R_['balance'])}.", ephemeral=True)

    @tarjeta.command(name="quitar-cancion", description="Staff: quita la canción del perfil de alguien")
    @app_commands.describe(miembro="A quién se la quitas")
    async def quitar_cancion(self, interaction: discord.Interaction, miembro: discord.Member):
        from core import profile_extras as PX

        if not Staff(interaction.user):
            return await interaction.response.send_message("Esto es para el staff.", ephemeral=True)
        Gone = await PX.Songs(Db(), None).Remove(interaction.guild.id, miembro.id)
        await interaction.response.send_message(f"Quitada la canción de {miembro.mention}." if Gone else f"{miembro.mention} no tenía canción.",
                                                ephemeral=True, allowed_mentions=NONE)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        """Last seen: a message in the server counts (at most once a minute per member)."""
        if message.author.bot or not message.guild:
            return
        from core import profile_extras as PX

        try:
            await PX.SeenFor(Db()).Touch(message.guild.id, message.author.id, "discord")
        except Exception:
            logger.debug("[Cards] Could not save last seen", exc_info=True)

    @tarjeta.command(name="medallas", description="Elige las medallas que salen en tu /perfil (hasta 5)")
    async def medallas(self, interaction: discord.Interaction):
        from cogs.Modules.Growth import medals as MG
        from core import medals as MD
        from core.staff.medals import CleanName

        await interaction.response.defer(ephemeral=True, thinking=True)
        Member = interaction.user
        Result = await MG.Check(Member)
        Doc = Result["doc"] or {}
        Options = []
        for M in MD.Public(Doc, Result["progress"], MG.IsBooster(Member)):
            if M["tier"]:
                Tier = "Booster" if M["id"] == "booster" else MD.TIER_NAMES[M["tier"] - 1]
                Options.append(discord.SelectOption(label=M["name"], description=Tier, value=M["id"], default=M["featured"]))
        for R_ in await MG.StaffMedals(Member):
            Options.append(discord.SelectOption(label=CleanName(R_.name)[:100], description="Medalla de staff", value=f"staff:{R_.id}",
                                                default=f"staff:{R_.id}" in (Doc.get("featured") or [])))
        if not Options:
            return await interaction.followup.send("Aún no tienes medallas. Mira cómo conseguirlas con `/medallas`.", ephemeral=True)
        await interaction.followup.send(f"Elige hasta {MD.FEATURED} medallas para tu `/perfil` (en este orden).",
                                        view=MedalPicker(Member, Options[:25]), ephemeral=True)

    @tarjeta.command(name="fondo", description="Elige el fondo de tu tarjeta")
    async def fondo(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        Doc = await Db()[CARDS].find_one({"_id": Key(interaction.guild.id, interaction.user.id)}) or {}
        Sheet = await asyncio.to_thread(R.Gallery)
        await interaction.followup.send(
            "Elige el número de tu fondo." + (f" Con {CUSTOM_WHO} puedes subir el tuyo con `/tarjeta subir`." if not Doc.get("custom") else ""),
            file=discord.File(io.BytesIO(Sheet), filename="fondos.jpg"), view=BannerPicker(interaction.user, bool(Doc.get("custom"))), ephemeral=True,
        )

    @tarjeta.command(name="subir", description="Sube tu propio banner (tag, boosters y VIP; lo revisa el staff)")
    @app_commands.describe(imagen="Tu banner: idealmente 1500×600 (como el de tu perfil de Discord)")
    async def subir(self, interaction: discord.Interaction, imagen: discord.Attachment):
        Member = interaction.user
        if not CanCustom(Member):
            return await interaction.response.send_message(f"Subir tu propio banner es para {CUSTOM_WHO}.", ephemeral=True)
        if imagen.size > MAX_UPLOAD or not (imagen.content_type or "").startswith("image/"):
            return await interaction.response.send_message("Sube una imagen (PNG, JPG o WEBP) de menos de 8 MB.", ephemeral=True)
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            Data = await asyncio.to_thread(R.PrepareUpload, await imagen.read())
        except ValueError as e:
            return await interaction.followup.send(str(e), ephemeral=True)
        await interaction.followup.send(
            "Así se vería tu tarjeta. Si te gusta, envíala al staff para que la revise.\n-# Se recorta a 1500×600 desde el centro.",
            file=await CardFile(Member, override=Data), view=SendForReview(self, Member, Data), ephemeral=True,
        )

    async def Submit(self, member: discord.Member, data: bytes) -> str:
        S = (await Store().Get(member.guild.id))["levels"]
        Channel = member.guild.get_channel(S.get("approval_channel") or 0)
        if not Channel:
            return "El staff todavía no ha elegido dónde se revisan los banners. Avísales."
        await Db()[CARDS].update_one({"_id": Key(member.guild.id, member.id)},
                                     {"$set": {"guild_id": member.guild.id, "user_id": member.id, "pending": data, "pending_at": L.Now()}}, upsert=True)
        embed = discord.Embed(title="Banner para revisar", color=LOJI_RED, description=f"{member.mention} quiere usar este banner en su tarjeta.")
        embed.set_image(url="attachment://banner.jpg")
        embed.set_footer(text="Solo se ve mientras tenga el tag, boostee o tenga un tier VIP")
        View = ui.View(timeout=None)
        View.add_item(ReviewButton("ok", member.id))
        View.add_item(ReviewButton("no", member.id))
        try:
            await Channel.send(embed=embed, file=discord.File(io.BytesIO(data), filename="banner.jpg"), view=View, allowed_mentions=NONE)
        except discord.HTTPException as e:
            return f"No pude enviarlo al staff: {e.text or e}"
        return "Enviado al staff. Te aviso por MD cuando lo revisen."


async def setup(client: commands.Bot) -> None:
    await client.add_cog(ProfileCards(client))
