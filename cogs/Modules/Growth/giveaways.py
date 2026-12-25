"""
/sorteo crear · terminar · repetir · cancelar · lista · participantes (see core/giveaways.py).

/sorteo crear opens a private builder: prize, time, winners, entry fee, design (default or your JSON), banner,
color, role to ping, required / blocked roles and roles with better odds. Then "Publicar".
"""

import asyncio
import logging
import random
from datetime import timedelta

import discord
from discord import app_commands, ui
from discord.ext import commands, tasks

from core import giveaways as G
from core.community import Color, ParseCardJson, Store

logger = logging.getLogger(__name__)
LOJI_RED = discord.Color.from_rgb(150, 12, 18)
NONE = discord.AllowedMentions.none()
TEMP_ROLES = "giveaway_temp_roles"  # roles won for some days
EXTRAS = {"min_account_days": 0, "min_member_days": 0, "claim_hours": 0, "auto_coins": 0, "auto_role": None,
          "auto_role_days": 0, "auto_vip": None, "auto_vip_days": 7, "manual_prize": "", "secret_prizes": [], "required_any": False}


def Db():
    from core.db import db

    return db


async def Settings(guild_id: int) -> dict:
    return (await Store().Get(guild_id))["giveaways"]


def Staff(member: discord.Member) -> bool:
    P = member.guild_permissions
    return P.administrator or P.manage_guild or P.manage_events


async def Participants(gw_id: str) -> int:
    return await Db()[G.ENTRIES].count_documents({"giveaway": gw_id})


def Render(gw: dict, participants: int) -> list[dict]:
    """The components of the giveaway message (its design + LOJI's buttons). Raises ValueError."""
    return G.Components(gw, participants)


async def SendRaw(http, channel_id: int, components: list[dict]) -> dict:
    from discord.http import Route

    Payload = {"flags": 1 << 15, "components": components, "allowed_mentions": {"parse": []}}
    return await http.request(Route("POST", "/channels/{channel_id}/messages", channel_id=channel_id), json=Payload)


async def EditRaw(http, channel_id: int, message_id: int, components: list[dict]):
    from discord.http import Route

    Payload = {"flags": 1 << 15, "components": components, "allowed_mentions": {"parse": []}}
    return await http.request(Route("PATCH", "/channels/{channel_id}/messages/{message_id}", channel_id=channel_id, message_id=message_id), json=Payload)


async def Charge(guild_id: int, user_id: int, amount: int, prize: str) -> str | None:
    """Takes the entry fee; returns a message for the user if it can't."""
    from core.economy.service import Economy, InsufficientFunds

    try:
        await Economy().Remove(guild_id, user_id, amount, f"Entrada al sorteo: {prize[:60]}", ref="sorteo")
    except InsufficientFunds:
        return f"No te alcanza: la entrada cuesta **{G.Coins(amount)}** monedas."
    return None


async def Refund(guild_id: int, user_id: int, amount: int, prize: str):
    from core.economy.constants import CREATED
    from core.economy.service import Economy

    try:
        await Economy().Add(guild_id, user_id, amount, f"Devolución del sorteo: {prize[:60]}", kind=CREATED, ref="sorteo")
    except Exception as e:
        logger.warning(f"[Giveaways] Refund to {user_id} failed: {e!r}")


# ---------------- the buttons on the message ----------------


class GiveawayButton(ui.DynamicItem[ui.Button], template=r"gw:(?P<act>join|info|claim):(?P<id>[A-Z0-9]{4,12})"):
    def __init__(self, act: str, gw_id: str):
        Label = {"join": "Participar", "info": "Info", "claim": "Reclamar premio"}[act]
        Style = discord.ButtonStyle.green if act == "claim" else discord.ButtonStyle.grey
        super().__init__(ui.Button(label=Label, style=Style, custom_id=f"gw:{act}:{gw_id}"))
        self.act, self.gw_id = act, gw_id

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["act"], match["id"])

    async def callback(self, interaction: discord.Interaction):
        Cog = interaction.client.get_cog("Giveaways")
        if not Cog:
            return await interaction.response.send_message("Los sorteos no están cargados ahora mismo.", ephemeral=True)
        if self.act == "join":
            await Cog.Join(interaction, self.gw_id)
        elif self.act == "claim":
            await Cog.Claim(interaction, self.gw_id)
        else:
            await Cog.Info(interaction, self.gw_id)


class LeaveView(ui.View):
    def __init__(self, cog, gw_id: str):
        super().__init__(timeout=120)
        self.cog, self.gw_id = cog, gw_id

    @ui.button(label="Salir del sorteo", style=discord.ButtonStyle.red)
    async def Leave(self, interaction: discord.Interaction, _):
        await self.cog.Leave(interaction, self.gw_id)


# ---------------- the builder (/sorteo crear) ----------------


def DraftEmbed(guild: discord.Guild, d: dict) -> discord.Embed:
    embed = discord.Embed(title="Nuevo sorteo", color=Color(d["color"], 0xBBA896))
    embed.description = (
        f"**Premio** {d['prize'] or '*sin poner*'}\n"
        + (f"**Descripción** {d['description']}\n" if d["description"] else "")
        + f"**Duración** {d['duration_text'] or '*sin poner*'} · **Ganadores** {d['winners']}\n"
        + f"**Entrada** {G.Coins(d['cost']) + ' monedas' if d['cost'] else 'gratis'}\n"
        + "**Canal** " + (f"<#{d['channel']}>" if d["channel"] else "*elígelo abajo*")
    )
    embed.add_field(name="Necesitan (uno de ellos)" if d.get("required_any") else "Necesitan (todos)", value=G.RolesText(d["required"], bool(d.get("required_any"))) or "—", inline=True)
    embed.add_field(name="No pueden", value=", ".join(f"<@&{R}>" for R in d["blocked"]) or "—", inline=True)
    embed.add_field(name="Más suerte", value="\n".join(f"<@&{B['role']}> x{B['x']:g}" for B in d["bonuses"]) or "—", inline=True)
    Extra = [X for X in (f"cuenta de {d['min_account_days']}+ días" if d.get("min_account_days") else "",
                          f"{d['min_member_days']}+ días en el servidor" if d.get("min_member_days") else "",
                          f"{d['claim_hours']} h para reclamar" if d.get("claim_hours") else "") if X]
    embed.add_field(name="Requisitos extra", value=" · ".join(Extra) or "—", inline=True)
    embed.add_field(name="Se entrega solo", value=G.AutoPrizeText(d) or "—", inline=True)
    if d.get("manual_prize") or d.get("secret_prizes"):
        Secrets = len(d.get("secret_prizes") or [])
        embed.add_field(name="Premio propio", value="\n".join(X for X in (
            f"A mano: {d['manual_prize']}" if d.get("manual_prize") else "",
            (f"{Secrets} código{'s' if Secrets != 1 else ''} por MD" + (" (el mismo para todos)" if Secrets == 1 else "")) if Secrets else "") if X), inline=True)
    embed.add_field(
        name="Diseño",
        value=("JSON propio" if d["json"] else "El de LOJI") + (" · banner" if d["banner"] else "") + (f" · avisa a <@&{d['ping']}>" if d["ping"] else ""),
        inline=False,
    )
    embed.set_footer(text="Las probabilidades: cuenta el bonus más alto de cada persona, no se suman")
    return embed


class Builder(ui.View):
    def __init__(self, cog, author: discord.Member, draft: dict):
        super().__init__(timeout=1800)
        self.cog, self.author, self.d = cog, author, draft
        Required = ui.RoleSelect(placeholder="Roles que necesitan (todos, o uno: en Requisitos extra)", min_values=0, max_values=G.MAX_ROLES, row=1)
        Required.callback = self.Roles("required")
        Blocked = ui.RoleSelect(placeholder="Roles que NO pueden participar", min_values=0, max_values=G.MAX_ROLES, row=2)
        Blocked.callback = self.Roles("blocked")
        Channel = ui.ChannelSelect(placeholder="Canal donde se publica", channel_types=[discord.ChannelType.text, discord.ChannelType.news], row=4)
        Channel.callback = self.PickChannel
        for Item in (Required, Blocked, Channel):
            self.add_item(Item)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author.id:
            await interaction.response.send_message("Este sorteo no es tuyo.", ephemeral=True)
            return False
        return True

    async def Refresh(self, interaction: discord.Interaction, note: str | None = None):
        Edit = interaction.edit_original_response if interaction.response.is_done() else interaction.response.edit_message
        await Edit(content=note, embed=DraftEmbed(interaction.guild, self.d), view=self)

    def Roles(self, key: str):
        async def Save(interaction: discord.Interaction):
            self.d[key] = [int(V) for V in interaction.data.get("values") or []]
            await self.Refresh(interaction)
        return Save

    async def PickChannel(self, interaction: discord.Interaction):
        self.d["channel"] = int(interaction.data["values"][0])
        await self.Refresh(interaction)

    @ui.button(label="Premio y tiempo", style=discord.ButtonStyle.blurple, row=0)
    async def Basics(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(BasicsModal(self))

    @ui.button(label="Diseño JSON", style=discord.ButtonStyle.grey, row=0)
    async def Json(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(JsonModal(self))

    @ui.button(label="Requisitos extra", style=discord.ButtonStyle.grey, row=0)
    async def Extra(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(ExtraModal(self))

    @ui.button(label="Premio automático", style=discord.ButtonStyle.grey, row=0)
    async def Auto(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(AutoModal(self))

    @ui.button(label="Apariencia y aviso", style=discord.ButtonStyle.grey, row=0)
    async def Look(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(LookModal(self))

    @ui.button(label="Más suerte para un rol", style=discord.ButtonStyle.grey, row=3)
    async def AddBonus(self, interaction: discord.Interaction, _):
        if len(self.d["bonuses"]) >= G.MAX_ROLES:
            return await interaction.response.send_message(f"Como mucho {G.MAX_ROLES} roles con bonus.", ephemeral=True)
        await interaction.response.send_modal(BonusModal(self))

    @ui.button(label="Premio propio", style=discord.ButtonStyle.grey, row=3)
    async def OwnPrize(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(OwnPrizeModal(self))

    @ui.button(label="Guardar bonus por defecto", style=discord.ButtonStyle.grey, row=3)
    async def SaveBonus(self, interaction: discord.Interaction, _):
        await Store().Set(interaction.guild.id, "giveaways", {"bonuses": self.d["bonuses"], "color": self.d["color"], "banner": self.d["banner"]})
        await self.Refresh(interaction, "Guardados: los próximos sorteos empiezan con estos bonus, este color y este banner.")

    @ui.button(label="Vista previa", style=discord.ButtonStyle.grey, row=3)
    async def Preview(self, interaction: discord.Interaction, _):
        from cogs.Modules.Community.community import SendJson

        try:
            Components = Render(self.cog.Sketch(interaction.guild, self.author, self.d), 0)
        except ValueError as e:
            return await interaction.response.send_message(f"No puedo mostrarlo: {e}", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        try:
            await SendJson(interaction.client.http, 0, Components, ephemeral_token=(interaction.application_id, interaction.token))
        except discord.HTTPException as e:
            await interaction.followup.send(f"Discord no aceptó el diseño: {e.text or e}", ephemeral=True)

    @ui.button(label="Publicar", style=discord.ButtonStyle.green, row=3)
    async def Publish(self, interaction: discord.Interaction, _):
        await interaction.response.defer()
        Note = await self.cog.Publish(interaction, self.d)
        if Note.startswith("Publicado"):
            self.stop()
            Edit = interaction.edit_original_response
            return await Edit(content=Note, embed=None, view=None)
        await self.Refresh(interaction, Note)


class BasicsModal(ui.Modal, title="Premio y tiempo"):
    def __init__(self, builder: Builder):
        super().__init__()
        self.b = builder
        D = builder.d
        self.prize = ui.TextInput(label="Premio", default=D["prize"] or None, max_length=150)
        self.description = ui.TextInput(label="Descripción (opcional)", default=D["description"] or None, style=discord.TextStyle.paragraph, max_length=800, required=False)
        self.duration = ui.TextInput(label="Duración (1d 2h, 90m, 3 días…)", default=D["duration_text"] or None, max_length=40)
        self.winners = ui.TextInput(label=f"Ganadores (1-{G.MAX_WINNERS})", default=str(D["winners"]), max_length=2)
        self.cost = ui.TextInput(label="Entrada en monedas (0 = gratis)", default=str(D["cost"]), max_length=9)
        for F in (self.prize, self.description, self.duration, self.winners, self.cost):
            self.add_item(F)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            G.ParseDuration(self.duration.value)
            Winners, Cost = int(self.winners.value), int(self.cost.value.replace(".", "").strip() or 0)
            assert 1 <= Winners <= G.MAX_WINNERS and Cost >= 0
        except ValueError as e:
            return await interaction.response.send_message(str(e) if "duración" in str(e) or "unidad" in str(e) else "Ganadores y entrada tienen que ser números.", ephemeral=True)
        except AssertionError:
            return await interaction.response.send_message(f"Ganadores de 1 a {G.MAX_WINNERS}, y la entrada no puede ser negativa.", ephemeral=True)
        self.b.d.update(prize=self.prize.value.strip(), description=self.description.value.strip(), duration_text=self.duration.value.strip(), winners=Winners, cost=Cost)
        await self.b.Refresh(interaction)


class JsonModal(ui.Modal, title="Diseño propio (Components V2)"):
    def __init__(self, builder: Builder):
        super().__init__()
        self.b = builder
        self.add_item(ui.TextDisplay(
            "Pega el JSON de tu diseño (o súbelo como archivo). Yo pongo los botones donde haya un texto que sea solo "
            "`{botones}`, o al final. Variables: `{premio}` `{descripcion}` `{ganadores}` `{ganadores_lista}` `{fin}` "
            "`{fin_fecha}` `{anfitrion}` `{participantes}` `{costo}` `{requisitos}` `{bloqueados}` `{bonus}` `{antiguedad}` `{reclamo}` `{premios_auto}` `{estado}` `{frase}`. "
            "Vacío = volver al diseño de LOJI."
        ))
        self.text = ui.TextInput(label="JSON", style=discord.TextStyle.paragraph, default=(builder.d["json"] or "")[:4000] or None, max_length=4000, required=False)
        self.add_item(self.text)
        self.file = ui.FileUpload(min_values=0, max_values=1, required=False)
        self.add_item(ui.Label(text="O sube un .json", component=self.file))

    async def on_submit(self, interaction: discord.Interaction):
        Text = self.text.value.strip()
        File = (self.file.values or [None])[0]
        if File:
            if File.size > 100_000:
                return await interaction.response.send_message("Ese archivo es demasiado grande.", ephemeral=True)
            Text = (await File.read()).decode("utf-8", "replace").strip()
        if Text:
            try:
                ParseCardJson(Text)
            except ValueError as e:
                return await interaction.response.send_message(f"Ese JSON no sirve: {e}", ephemeral=True)
        self.b.d["json"] = Text or None
        await self.b.Refresh(interaction, "Diseño propio cargado. Mira la vista previa." if Text else "Vuelves al diseño de LOJI.")


class LookModal(ui.Modal, title="Apariencia y aviso"):
    def __init__(self, builder: Builder):
        super().__init__()
        self.b = builder
        D = builder.d
        self.banner = ui.TextInput(label="Banner (enlace, solo diseño de LOJI)", default=D["banner"] or None, max_length=400, required=False)
        self.color = ui.TextInput(label="Color de la línea (hex)", default=D["color"], max_length=7)
        self.ping = ui.RoleSelect(min_values=0, max_values=1, required=False)
        self.add_item(self.banner)
        self.add_item(self.color)
        self.add_item(ui.Label(text="Rol al que aviso al publicar (opcional)", component=self.ping))

    async def on_submit(self, interaction: discord.Interaction):
        from core.community import ValidColor

        Banner, Color_ = self.banner.value.strip(), self.color.value.strip()
        if Banner and not Banner.startswith(("http://", "https://")):
            return await interaction.response.send_message("El banner tiene que ser un enlace `https://`.", ephemeral=True)
        if not ValidColor(Color_):
            return await interaction.response.send_message("El color va en hex, por ejemplo `#BBA896`.", ephemeral=True)
        Roles = self.ping.values
        self.b.d.update(banner=Banner, color=Color_ if Color_.startswith("#") else f"#{Color_}", ping=Roles[0].id if Roles else None)
        await self.b.Refresh(interaction)


class ExtraModal(ui.Modal, title="Requisitos extra"):
    def __init__(self, builder: "Builder"):
        super().__init__()
        self.b = builder
        D = builder.d
        self.account = ui.TextInput(label="Días mínimos de la cuenta de Discord (0 = no)", default=str(D["min_account_days"]), max_length=4)
        self.member = ui.TextInput(label="Días mínimos en el servidor (0 = no)", default=str(D["min_member_days"]), max_length=4)
        self.claim = ui.TextInput(label="Horas para reclamar (0 = no hace falta)", default=str(D["claim_hours"]), max_length=3)
        for F in (self.account, self.member, self.claim):
            self.add_item(F)
        self.mode = ui.Select(options=[
            discord.SelectOption(label="Todos los roles", value="all", default=not D.get("required_any")),
            discord.SelectOption(label="Basta con uno de ellos", value="any", default=bool(D.get("required_any")))])
        self.add_item(ui.Label(text="Roles que necesitan", description="¿Hay que tenerlos todos o basta con uno?", component=self.mode))

    async def on_submit(self, interaction: discord.Interaction):
        try:
            Account, Member, Claim = int(self.account.value or 0), int(self.member.value or 0), int(self.claim.value or 0)
            assert 0 <= Account <= 3650 and 0 <= Member <= 3650 and 0 <= Claim <= 168
        except (ValueError, AssertionError):
            return await interaction.response.send_message("Números: días hasta 3650 y horas para reclamar hasta 168 (una semana).", ephemeral=True)
        self.b.d.update(min_account_days=Account, min_member_days=Member, claim_hours=Claim,
                        required_any=(self.mode.values or ["all"])[0] == "any")
        await self.b.Refresh(interaction)


class AutoModal(ui.Modal, title="Premio automático"):
    def __init__(self, builder: "Builder"):
        super().__init__()
        self.b = builder
        D = builder.d
        self.coins = ui.TextInput(label="Monedas para cada ganador (0 = no)", default=str(D["auto_coins"]), max_length=9)
        Defaults = [discord.SelectDefaultValue(id=D["auto_role"], type=discord.SelectDefaultValueType.role)] if D.get("auto_role") else []
        self.role = ui.RoleSelect(min_values=0, max_values=1, required=False, default_values=Defaults)
        self.days = ui.TextInput(label="Días con ese rol (0 = para siempre)", default=str(D["auto_role_days"]), max_length=4)
        from core.vip import ORDER, TIERS

        self.tier = ui.Select(options=[discord.SelectOption(label="Ninguno", value="none", default=not D.get("auto_vip"))]
                              + [discord.SelectOption(label=TIERS[T]["name"], value=T, default=D.get("auto_vip") == T) for T in ORDER])
        self.vip_days = ui.TextInput(label="Días de ese tier VIP", default=str(D["auto_vip_days"]), max_length=3)
        self.add_item(self.coins)
        self.add_item(ui.Label(text="Rol que se lleva cada ganador (opcional)", component=self.role))
        self.add_item(self.days)
        self.add_item(ui.Label(text="Tier VIP de regalo (opcional)", component=self.tier))
        self.add_item(self.vip_days)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            Coins_, Days, VipDays = int(self.coins.value.replace(".", "") or 0), int(self.days.value or 0), int(self.vip_days.value or 7)
            assert Coins_ >= 0 and 0 <= Days <= 3650 and 1 <= VipDays <= 365
        except (ValueError, AssertionError):
            return await interaction.response.send_message("Monedas: un número; días del rol hasta 3650; días VIP de 1 a 365.", ephemeral=True)
        Role = self.role.values[0] if self.role.values else None
        if Role and (Role.managed or Role >= interaction.guild.me.top_role):
            return await interaction.response.send_message("No puedo dar ese rol (es automático o está por encima del mío).", ephemeral=True)
        Tier = (self.tier.values or ["none"])[0]
        if Coins_:
            from core.bot.Module import ModuleCheck
            from core.economy.constants import MODULE

            if not await ModuleCheck(interaction.guild.id, MODULE):
                return await interaction.response.send_message("La economía está apagada: no puedo dar monedas.", ephemeral=True)
        self.b.d.update(auto_coins=Coins_, auto_role=Role.id if Role else None, auto_role_days=Days,
                        auto_vip=None if Tier == "none" else Tier, auto_vip_days=VipDays)
        await self.b.Refresh(interaction)


class BonusModal(ui.Modal, title="Más suerte para un rol"):
    def __init__(self, builder: Builder):
        super().__init__()
        self.b = builder
        self.role = ui.RoleSelect(min_values=1, max_values=1)
        self.add_item(ui.Label(text="Rol", component=self.role))
        self.x = ui.TextInput(label="Multiplicador (1.2 = 20 % más · 1 = quitarlo)", placeholder="1.2", max_length=5)
        self.add_item(self.x)

    async def on_submit(self, interaction: discord.Interaction):
        Role = self.role.values[0]
        Others = [B for B in self.b.d["bonuses"] if B["role"] != Role.id]
        if self.x.value.strip().lower().lstrip("x").replace(",", ".") in ("1", "1.0", "0"):  # 1 = no bonus for that role
            self.b.d["bonuses"] = Others
            return await self.b.Refresh(interaction, f"Sin bonus para {Role.mention}.")
        try:
            X = G.ParseBonus(self.x.value)
        except ValueError as e:
            return await interaction.response.send_message(str(e), ephemeral=True)
        self.b.d["bonuses"] = Others + [{"role": Role.id, "x": X}]
        await self.b.Refresh(interaction)


class OwnPrizeModal(ui.Modal, title="Premio propio"):
    def __init__(self, builder: "Builder"):
        super().__init__()
        self.b = builder
        D = builder.d
        self.manual = ui.TextInput(label="Premio que entregas tú (opcional)", default=D.get("manual_prize") or None, required=False,
                                   max_length=G.MANUAL_MAX, placeholder="Nitro Basic, un dibujo, un rol hecho a medida…")
        self.secrets = ui.TextInput(label="Códigos o enlaces por MD (uno por línea)", style=discord.TextStyle.paragraph, required=False,
                                    default="\n".join(D.get("secret_prizes") or [])[:4000] or None, max_length=4000,
                                    placeholder="Uno por ganador, en orden. Con uno solo, se lo mando a todos. Nadie más los ve.")
        self.add_item(self.manual)
        self.add_item(self.secrets)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            Secrets = G.ParseSecrets(self.secrets.value)
        except ValueError as e:
            return await interaction.response.send_message(str(e), ephemeral=True)
        self.b.d.update(manual_prize=" ".join(self.manual.value.split()), secret_prizes=Secrets)
        Note = None
        if len(Secrets) > 1 and len(Secrets) < int(self.b.d["winners"]):
            Note = f"Ojo: hay {len(Secrets)} códigos y {self.b.d['winners']} ganadores; a los que falten te avisaré para que se lo des tú."
        await self.b.Refresh(interaction, Note)


# ---------------- the cog ----------------


class Giveaways(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
        self.pending: dict[str, asyncio.Task] = {}  # giveaway -> its pending participant-count update
        self.locks: dict[str, asyncio.Lock] = {}
        self.Loop.start()

    async def cog_load(self):
        self.client.add_dynamic_items(GiveawayButton)

    def cog_unload(self):
        self.Loop.cancel()

    def Lock(self, key: str) -> asyncio.Lock:
        return self.locks.setdefault(key, asyncio.Lock())

    sorteo = app_commands.Group(name="sorteo", description="Sorteos", guild_only=True, default_permissions=discord.Permissions(manage_events=True))

    # ---- creating ----

    def Sketch(self, guild: discord.Guild, author, d: dict, gw_id: str = "PREVIEW") -> dict:
        """A giveaway document from the builder's draft."""
        try:
            Ends = G.Now() + G.ParseDuration(d["duration_text"])
        except ValueError:
            Ends = G.Now() + timedelta(days=1)
        return {
            "_id": gw_id, "guild_id": guild.id, "channel_id": d["channel"], "message_id": None, "host": author.id,
            "prize": d["prize"] or "Premio sorpresa", "description": d["description"], "winners_count": d["winners"],
            "cost": d["cost"], "required": d["required"], "blocked": d["blocked"], "bonuses": d["bonuses"],
            "json": d["json"], "banner": d["banner"], "color": d["color"], "ping": d["ping"], "conditions": d.get("conditions") or [],
            "phrase": d.get("phrase") or random.choice(G.PHRASES), "status": "active", "ends_at": Ends,
            "created_at": G.Now(), "winners": [], "rerolled": [],
            **{K: d.get(K, V) for K, V in EXTRAS.items()}, "pending_claims": {}, "claimed": [], "expired": [],
        }

    @sorteo.command(name="crear", description="Crea un sorteo: premio, tiempo, requisitos, bonus, entrada y diseño")
    async def crear(self, interaction: discord.Interaction):
        if not Staff(interaction.user):
            return await interaction.response.send_message("Solo el staff con **Gestionar eventos** crea sorteos.", ephemeral=True)
        S = await Settings(interaction.guild.id)
        Draft = {"prize": "", "description": "", "duration_text": "", "winners": 1, "cost": 0, "json": None,
                 "banner": S.get("banner") or "", "color": S.get("color") or "#BBA896", "ping": None, "required": [], "blocked": [],
                 "bonuses": [B for B in S.get("bonuses") or [] if interaction.guild.get_role(B["role"])],
                 "channel": interaction.channel.id if isinstance(interaction.channel, discord.TextChannel) else None,
                 "phrase": random.choice(G.PHRASES), **EXTRAS}
        View = Builder(self, interaction.user, Draft)
        await interaction.response.send_message(embed=DraftEmbed(interaction.guild, Draft), view=View, ephemeral=True)

    async def Publish(self, interaction: discord.Interaction, d: dict) -> str:
        return (await self.Post(interaction.guild, interaction.user, d))[1]

    async def Post(self, Guild: discord.Guild, author, d: dict) -> tuple[dict | None, str]:
        """Publishes a giveaway from a draft (Discord's builder or the website). (the giveaway or None, what happened)."""
        from core.bot.Module import ModuleCheck
        from core.economy.constants import MODULE
        from core.economy.shop import NewId

        if not d["prize"] or not d["duration_text"]:
            return None, "Falta el premio o la duración: pulsa **Premio y tiempo**."
        Channel = Guild.get_channel(d["channel"] or 0)
        if not Channel:
            return None, "Elige el canal donde se publica."
        if d["cost"] and not await ModuleCheck(Guild.id, MODULE):
            return None, "La economía está apagada: no puedo cobrar entrada."
        Gw = self.Sketch(Guild, author, d, NewId(8))
        if d.get("ends_at"):  # the website sends the end itself
            Gw["ends_at"] = d["ends_at"]
        try:
            Components = Render(Gw, 0)
        except ValueError as e:
            return None, f"El diseño no sirve: {e}"
        Ping = Guild.get_role(d["ping"] or 0)
        try:
            Message = await SendRaw(self.client.http, Channel.id, Components)
            if Ping:  # after the message, so the ping points at it (@everyone is the server's default role)
                await Channel.send(Ping.mention, allowed_mentions=discord.AllowedMentions(roles=[Ping], everyone=Ping.is_default()))
        except discord.HTTPException as e:
            return None, f"No pude publicar en {Channel.mention}: {e.text or e}"
        Gw.update(channel_id=Channel.id, message_id=int(Message["id"]), source=d.get("source") or "discord")
        await Db()[G.GIVEAWAYS].insert_one(Gw)
        return Gw, f"Publicado en {Channel.mention}: **{Gw['prize']}** · termina {G.Values(Gw, 0)['fin']} · ID `{Gw['_id']}`"

    # ---- joining ----

    async def Join(self, interaction: discord.Interaction, gw_id: str):
        Gw = await Db()[G.GIVEAWAYS].find_one({"_id": gw_id, "guild_id": interaction.guild.id})
        if not Gw or Gw["status"] != "active" or G.Aware(Gw["ends_at"]) <= G.Now():
            return await interaction.response.send_message("Este sorteo ya terminó.", ephemeral=True)
        Member = interaction.user
        if Member.id == Gw.get("host"):
            return await interaction.response.send_message("Eres quien organiza este sorteo: no puedes participar en él.", ephemeral=True)
        Key = f"{gw_id}:{Member.id}"
        if await Db()[G.ENTRIES].find_one({"_id": Key}):
            return await interaction.response.send_message("Ya estás dentro. ¿Te arrepientes?", view=LeaveView(self, gw_id), ephemeral=True)
        Roles = {R.id for R in Member.roles}
        Ok, Why = G.Eligible(Roles, Gw.get("required") or [], Gw.get("blocked") or [], bool(Gw.get("required_any")))
        if Ok:
            Ok, Why = G.AgeOk(getattr(Member, "created_at", None), getattr(Member, "joined_at", None), G.Now(), Gw)
        if not Ok:
            return await interaction.response.send_message(f"No puedes participar. {Why}", ephemeral=True, allowed_mentions=NONE)
        await interaction.response.defer(ephemeral=True, thinking=True)
        async with self.Lock(Key):
            if await Db()[G.ENTRIES].find_one({"_id": Key}):
                return await interaction.followup.send("Ya estás dentro.", ephemeral=True)
            if Gw.get("cost"):
                Problem = await Charge(interaction.guild.id, Member.id, Gw["cost"], Gw["prize"])
                if Problem:
                    return await interaction.followup.send(Problem, ephemeral=True)
            await Db()[G.ENTRIES].insert_one({"_id": Key, "giveaway": gw_id, "guild_id": interaction.guild.id, "user_id": Member.id,
                                              "at": G.Now(), "paid": int(Gw.get("cost") or 0)})
        X, Role = G.Weight(Roles, Gw.get("bonuses") or [])
        Lines = ["**Estás dentro.** Ahora a esperar y fingir que no te importa."]
        if Gw.get("cost"):
            Lines.append(f"-# Pagaste {G.Coins(Gw['cost'])} monedas. Si se cancela, te las devuelvo.")
        if Role:
            Lines.append(f"-# Tienes **x{X:g}** de suerte por <@&{Role}>.")
        await interaction.followup.send("\n".join(Lines), ephemeral=True, allowed_mentions=NONE)
        self.UpdateSoon(Gw)

    async def Leave(self, interaction: discord.Interaction, gw_id: str):
        Gw = await Db()[G.GIVEAWAYS].find_one({"_id": gw_id})
        if not Gw or Gw["status"] != "active":
            return await interaction.response.edit_message(content="Este sorteo ya terminó.", view=None)
        Entry = await Db()[G.ENTRIES].find_one_and_delete({"_id": f"{gw_id}:{interaction.user.id}"})
        if not Entry:
            return await interaction.response.edit_message(content="Ya no estabas dentro.", view=None)
        if Entry.get("paid"):
            await Refund(interaction.guild.id, interaction.user.id, Entry["paid"], Gw["prize"])
        await interaction.response.edit_message(content="Saliste del sorteo." + (" Te devolví la entrada." if Entry.get("paid") else ""), view=None)
        self.UpdateSoon(Gw)

    async def Info(self, interaction: discord.Interaction, gw_id: str):
        Gw = await Db()[G.GIVEAWAYS].find_one({"_id": gw_id, "guild_id": interaction.guild.id})
        if not Gw:
            return await interaction.response.send_message("Ese sorteo ya no existe.", ephemeral=True)
        Entries = await Db()[G.ENTRIES].find({"giveaway": gw_id}).to_list(length=None)
        V = G.Values(Gw, len(Entries))
        embed = discord.Embed(title=Gw["prize"], color=Color(Gw.get("color") or "#BBA896", 0xBBA896))
        Lines = [f"**Estado** {V['estado']} · termina {V['fin']}", f"**Ganadores** {V['ganadores']} · **Participantes** {V['participantes']}",
                 f"**Entrada** {V['costo']}"]
        if V["requisitos"]:
            Lines.append(f"**Necesitas** {V['requisitos']}")
        if V["bloqueados"]:
            Lines.append(f"**No pueden** {V['bloqueados']}")
        if V["bonus"]:
            Lines.append(f"**Más suerte** {V['bonus']} (cuenta el más alto)")
        Mine = next((E for E in Entries if E["user_id"] == interaction.user.id), None)
        if Mine and Gw["status"] == "active":
            Guild = interaction.guild
            Total = 0.0
            for E in Entries:
                M = Guild.get_member(E["user_id"])
                Total += G.Weight({R.id for R in M.roles}, Gw.get("bonuses") or [])[0] if M else 1.0
            X, _ = G.Weight({R.id for R in interaction.user.roles}, Gw.get("bonuses") or [])
            Lines.append(f"\n**Estás dentro** · suerte x{X:g} · probabilidad aproximada **{G.Chance(X, Total, Gw['winners_count']) * 100:.1f} %**")
        elif Gw["status"] == "active":
            Lines.append("\n-# Todavía no participas.")
        if Gw.get("winners"):
            Lines.append(f"\n**Ganadores** {V['ganadores_lista']}")
        embed.description = "\n".join(Lines)
        embed.set_footer(text=f"ID {gw_id} · elegido al azar y con pesos justos")
        await interaction.response.send_message(embed=embed, ephemeral=True, allowed_mentions=NONE)

    # ---- the message ----

    def UpdateSoon(self, gw: dict):
        """Updates the participant count on the message at most every COUNT_EVERY seconds."""
        Old = self.pending.get(gw["_id"])
        if Old and not Old.done():
            return

        async def Later():
            try:
                await asyncio.sleep(G.COUNT_EVERY)
                Fresh = await Db()[G.GIVEAWAYS].find_one({"_id": gw["_id"]})
                if Fresh and Fresh["status"] == "active":
                    await self.Redraw(Fresh)
            except asyncio.CancelledError:
                pass
            except Exception as e:
                logger.warning(f"[Giveaways] Count update for {gw['_id']} failed: {e!r}")
        self.pending[gw["_id"]] = asyncio.create_task(Later())

    async def Redraw(self, gw: dict):
        try:
            await EditRaw(self.client.http, gw["channel_id"], gw["message_id"], Render(gw, await Participants(gw["_id"])))
        except (discord.HTTPException, ValueError) as e:
            logger.warning(f"[Giveaways] Couldn't update {gw['_id']}: {e}")

    # ---- ending ----

    @tasks.loop(seconds=20)
    async def Loop(self):
        try:
            Due = await Db()[G.GIVEAWAYS].find({"status": "active", "ends_at": {"$lte": G.Now()}}).to_list(length=50)
        except Exception as e:
            return logger.warning(f"[Giveaways] Loop failed: {e!r}")
        for Gw in Due:
            try:
                await self.End(Gw["_id"])
            except Exception as e:
                logger.exception(f"[Giveaways] Ending {Gw['_id']} failed: {e!r}")
        try:
            await self.Expire()
            await self.TempRoles()
        except Exception as e:
            logger.warning(f"[Giveaways] Claims / temporary roles failed: {e!r}")

    @Loop.before_loop
    async def BeforeLoop(self):
        await self.client.wait_until_ready()

    async def Pool(self, guild: discord.Guild, gw: dict, exclude: set[int]) -> list[tuple[int, float]]:
        """Who can win: still in the server, still meeting the requirements, with their odds right now."""
        Out = []
        for E in await Db()[G.ENTRIES].find({"giveaway": gw["_id"]}).to_list(length=None):
            Member = guild.get_member(E["user_id"])
            if not Member or E["user_id"] in exclude or E["user_id"] == gw.get("host"):  # the host never wins their own
                continue
            Roles = {R.id for R in Member.roles}
            if not G.Eligible(Roles, gw.get("required") or [], gw.get("blocked") or [], bool(gw.get("required_any")))[0]:
                continue
            if not G.AgeOk(getattr(Member, "created_at", None), getattr(Member, "joined_at", None), G.Now(), gw)[0]:
                continue
            Out.append((E["user_id"], G.Weight(Roles, gw.get("bonuses") or [])[0]))
        return Out

    async def End(self, gw_id: str, by: int | None = None) -> str:
        Gw = await Db()[G.GIVEAWAYS].find_one_and_update({"_id": gw_id, "status": "active"}, {"$set": {"status": "ended", "ended_by": by}})
        if not Gw:
            return "Ese sorteo ya no está en curso."
        Gw["status"] = "ended"
        if by:  # ended early: it ends now
            Gw["ends_at"] = G.Now()
            await Db()[G.GIVEAWAYS].update_one({"_id": gw_id}, {"$set": {"ends_at": Gw["ends_at"]}})
        Guild = self.client.get_guild(Gw["guild_id"])
        if not Guild:
            return "No encuentro el servidor."
        Total = await Participants(gw_id)
        Pool = await self.Pool(Guild, Gw, set())
        Winners = G.Draw(Pool, Gw["winners_count"])
        Gw["winners"] = Winners
        await Db()[G.GIVEAWAYS].update_one({"_id": gw_id}, {"$set": {"winners": Winners}})
        await self.Redraw(Gw)
        await self.AfterWin(Guild, Gw, Winners)
        await self.Announce(Guild, Gw, Winners, Total)
        return f"Terminado: {len(Winners)} ganador{'es' if len(Winners) != 1 else ''} de {Total} participantes."

    async def Announce(self, guild: discord.Guild, gw: dict, winners: list[int], total: int, reroll: bool = False):
        Channel = guild.get_channel(gw["channel_id"])
        if not Channel:
            return
        Values = {"ganadores": " ".join(f"<@{U}>" for U in winners), "premio": discord.utils.escape_markdown(gw["prize"])}
        if winners:
            Text = ("Repetimos. " if reroll else "") + random.choice(G.WIN_LINES)
        else:
            Text = G.NOBODY if not total else G.NOBODY_VALID
        for K, V in Values.items():
            Text = Text.replace("{" + K + "}", V)
        Claim = int(gw.get("claim_hours") or 0) and winners
        View = None
        if Claim:
            Until = G.Now() + timedelta(hours=int(gw["claim_hours"]))
            Text += f"\n-# Tenéis hasta {discord.utils.format_dt(Until, 'R')} para pulsar **Reclamar premio**; si no, elijo a otra persona."
            View = ui.View(timeout=None)
            View.add_item(GiveawayButton("claim", gw["_id"]))
        Extra = {"view": View} if View else {}
        try:
            await Channel.send(Text, reference=Channel.get_partial_message(gw["message_id"]), mention_author=False,
                               allowed_mentions=discord.AllowedMentions(users=[discord.Object(U) for U in winners], roles=False, everyone=False), **Extra)
        except discord.HTTPException:
            try:
                await Channel.send(Text, allowed_mentions=discord.AllowedMentions(users=[discord.Object(U) for U in winners], roles=False, everyone=False), **Extra)
            except discord.HTTPException:
                pass
        Jump = f"https://discord.com/channels/{guild.id}/{gw['channel_id']}/{gw['message_id']}"
        for U in winners:
            Member = guild.get_member(U)
            if not Member:
                continue
            Auto = G.AutoPrizeText(gw)
            How = (f"Pulsa **Reclamar premio** en el sorteo antes de {gw['claim_hours']} h o se lo daré a otra persona." if Claim
                   else (f"Ya te entregué: {Auto}." if Auto else ""))
            if gw.get("manual_prize"):
                How += f"\n**{discord.utils.escape_markdown(gw['manual_prize'])}** te lo entrega <@{gw['host']}>."
            embed = discord.Embed(title="Ganaste un sorteo", color=LOJI_RED,
                                  description=f"Te llevas **{discord.utils.escape_markdown(gw['prize'])}** en **{guild.name}**.\n[Ver el sorteo]({Jump})\n"
                                              + (f"{How}\n" if How else "") + f"-# Para lo demás, habla con <@{gw['host']}>.")
            try:
                await Member.send(embed=embed)
            except discord.HTTPException:
                pass

    # ---- claiming and automatic prizes ----

    async def AfterWin(self, guild: discord.Guild, gw: dict, winners: list[int]):
        """With a claim deadline the winners have to claim; without one, the automatic prizes go out now."""
        if not winners:
            return
        if int(gw.get("claim_hours") or 0):
            Until = G.Now() + timedelta(hours=int(gw["claim_hours"]))
            Pending = {**(gw.get("pending_claims") or {}), **{str(U): Until for U in winners}}
            gw["pending_claims"] = Pending
            await Db()[G.GIVEAWAYS].update_one({"_id": gw["_id"]}, {"$set": {"pending_claims": Pending}})
            return
        for U in winners:
            await self.Deliver(guild, gw, U)

    async def Deliver(self, guild: discord.Guild, gw: dict, user_id: int):
        """The automatic prizes: coins, a role (maybe for some days) and a VIP tier for some days."""
        Member = guild.get_member(user_id)
        if int(gw.get("auto_coins") or 0):
            from core.economy.constants import CREATED
            from core.economy.service import Economy

            try:
                await Economy().Add(guild.id, user_id, int(gw["auto_coins"]), f"Sorteo: {gw['prize'][:60]}", kind=CREATED, ref="sorteo")
            except Exception as e:
                logger.warning(f"[Giveaways] Coins for {user_id}: {e!r}")
        Role = guild.get_role(gw.get("auto_role") or 0)
        if Role and Member:
            try:
                await Member.add_roles(Role, reason=f"Sorteo {gw['_id']}")
                if int(gw.get("auto_role_days") or 0):
                    await Db()[TEMP_ROLES].insert_one({"guild_id": guild.id, "user_id": user_id, "role": Role.id,
                                                       "until": G.Now() + timedelta(days=int(gw["auto_role_days"])), "giveaway": gw["_id"]})
            except discord.HTTPException as e:
                logger.warning(f"[Giveaways] Role for {user_id}: {e}")
        if gw.get("auto_vip") and Member:
            from cogs.Modules.Community.vip import Save as VipSave, Settings as VipSettings

            Tier = (await VipSettings(guild.id)).get(f"role_{gw['auto_vip']}")
            TierRole = guild.get_role(Tier or 0)
            if TierRole:
                try:
                    await Member.add_roles(TierRole, reason=f"Sorteo {gw['_id']}: tier VIP")
                    await VipSave(guild.id, user_id, {"gift": {"tier": gw["auto_vip"], "until": G.Now() + timedelta(days=int(gw.get("auto_vip_days") or 7)),
                                                               "by": gw["host"]}})
                except discord.HTTPException as e:
                    logger.warning(f"[Giveaways] VIP tier for {user_id}: {e}")
        if gw.get("secret_prizes"):
            await self.SendSecret(guild, gw["_id"], user_id)

    async def SendSecret(self, guild: discord.Guild, gw_id: str, user_id: int):
        """The host's code or link, privately: each winner gets one (and keeps it if they're drawn again)."""
        async with self.Lock(f"secret:{gw_id}"):
            Gw = await Db()[G.GIVEAWAYS].find_one({"_id": gw_id})
            if not Gw or str(user_id) in (Gw.get("secret_given") or {}):
                return
            Code = G.NextSecret(Gw.get("secret_prizes") or [], Gw.get("secret_given") or {}, user_id)
            Prize = discord.utils.escape_markdown(Gw["prize"])
            Host = guild.get_member(Gw["host"])
            if Code is None:
                if Host:
                    try:
                        await Host.send(f"⚠️ No quedan códigos del sorteo **{Prize}** para <@{user_id}>: dáselo tú, por favor.")
                    except discord.HTTPException:
                        pass
                return
            await Db()[G.GIVEAWAYS].update_one({"_id": gw_id}, {"$set": {f"secret_given.{user_id}": Code}})
        Member = guild.get_member(user_id)
        embed = discord.Embed(title="🎁 Tu premio", color=LOJI_RED,
                              description=f"Del sorteo **{Prize}** en **{guild.name}**:\n||{discord.utils.escape_markdown(Code)}||\n"
                                          f"-# Solo tú lo ves. Si hay algún problema, habla con <@{Gw['host']}>.")
        try:
            await Member.send(embed=embed)
        except (discord.HTTPException, AttributeError):
            if Host:
                try:
                    await Host.send(f"⚠️ No pude mandarle por MD su premio de **{Prize}** a <@{user_id}> (tiene los MD cerrados): dáselo tú.")
                except discord.HTTPException:
                    pass

    async def Claim(self, interaction: discord.Interaction, gw_id: str):
        Key = f"pending_claims.{interaction.user.id}"
        Gw = await Db()[G.GIVEAWAYS].find_one({"_id": gw_id, "guild_id": interaction.guild.id})
        if not Gw:
            return await interaction.response.send_message("Ese sorteo ya no existe.", ephemeral=True)
        if interaction.user.id in (Gw.get("claimed") or []):
            return await interaction.response.send_message("Ya reclamaste este premio.", ephemeral=True)
        Until = (Gw.get("pending_claims") or {}).get(str(interaction.user.id))
        if not Until:
            return await interaction.response.send_message("Este botón es para quien ganó. Suerte en el próximo.", ephemeral=True)
        if G.Now() >= G.Aware(Until):
            return await interaction.response.send_message("Se te pasó el plazo para reclamarlo, lo siento.", ephemeral=True)
        Taken = await Db()[G.GIVEAWAYS].find_one_and_update({"_id": gw_id, Key: {"$exists": True}},
                                                            {"$unset": {Key: ""}, "$push": {"claimed": interaction.user.id}})
        if not Taken:
            return await interaction.response.send_message("Ya reclamaste este premio.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        await self.Deliver(interaction.guild, Gw, interaction.user.id)
        Auto = G.AutoPrizeText(Gw)
        Hand = f"\n**{discord.utils.escape_markdown(Gw['manual_prize'])}** te lo entrega <@{Gw['host']}>." if Gw.get("manual_prize") else ""
        await interaction.followup.send(f"Reclamado: **{discord.utils.escape_markdown(Gw['prize'])}** es tuyo." + (f"\nYa tienes: {Auto}." if Auto else "") + Hand
                                        + f"\n-# Para lo demás, habla con <@{Gw['host']}>.", ephemeral=True, allowed_mentions=NONE)
        Channel = interaction.guild.get_channel(Gw["channel_id"])
        if Channel:
            try:
                await Channel.send(f"{interaction.user.mention} reclamó su premio: **{discord.utils.escape_markdown(Gw['prize'])}**.", allowed_mentions=NONE)
            except discord.HTTPException:
                pass

    async def Expire(self):
        """Winners who didn't claim in time: someone else is drawn in their place."""
        for Gw in await Db()[G.GIVEAWAYS].find({"status": "ended", "pending_claims": {"$nin": [None, {}]}}).to_list(length=50):
            Late = G.ExpiredClaims(Gw.get("pending_claims") or {}, G.Now())
            if not Late:
                continue
            Guild = self.client.get_guild(Gw["guild_id"])
            if not Guild:
                continue
            async with self.Lock(f"reroll:{Gw['_id']}"):
                Removed = await Db()[G.GIVEAWAYS].find_one_and_update(
                    {"_id": Gw["_id"]}, {"$unset": {f"pending_claims.{U}": "" for U in Late}, "$push": {"expired": {"$each": Late}}})
                if not Removed:
                    continue
                Gw = await Db()[G.GIVEAWAYS].find_one({"_id": Gw["_id"]})
                Before = set(Gw.get("winners") or []) | set(Gw.get("rerolled") or []) | set(Gw.get("expired") or [])
                New = G.Draw(await self.Pool(Guild, Gw, Before), len(Late))
                Winners = [U for U in Gw.get("winners") or [] if U not in Late] + New
                Gw["winners"] = Winners
                await Db()[G.GIVEAWAYS].update_one({"_id": Gw["_id"]}, {"$set": {"winners": Winners}})
            await self.Redraw(Gw)
            Channel = Guild.get_channel(Gw["channel_id"])
            if Channel:
                Late_ = " ".join(f"<@{U}>" for U in Late)
                try:
                    await Channel.send(f"{Late_} no reclamó a tiempo." + ("" if New else " No queda nadie más que pueda ganar."), allowed_mentions=NONE)
                except discord.HTTPException:
                    pass
            if New:
                await self.AfterWin(Guild, Gw, New)
                await self.Announce(Guild, Gw, New, await Participants(Gw["_id"]), reroll=True)

    async def TempRoles(self):
        """Roles won for some days go when their time is up."""
        for Doc in await Db()[TEMP_ROLES].find({"until": {"$lte": G.Now()}}).to_list(length=100):
            Guild = self.client.get_guild(Doc["guild_id"])
            Member = Guild.get_member(Doc["user_id"]) if Guild else None
            Role = Guild.get_role(Doc["role"]) if Guild else None
            if Member and Role and Role in Member.roles:
                try:
                    await Member.remove_roles(Role, reason="Sorteo: terminó el rol temporal")
                except discord.HTTPException:
                    continue
            await Db()[TEMP_ROLES].delete_one({"_id": Doc["_id"]})

    # ---- staff commands ----

    async def Ids(self, interaction: discord.Interaction, current: str, statuses: tuple) -> list[app_commands.Choice[str]]:
        Docs = await Db()[G.GIVEAWAYS].find({"guild_id": interaction.guild.id, "status": {"$in": list(statuses)}}).sort("created_at", -1).to_list(length=25)
        Text = (current or "").lower()
        State = {"active": "en curso", "ended": "terminado", "cancelled": "cancelado"}
        return [app_commands.Choice(name=f"{D['prize'][:70]} · {State[D['status']]} · {D['_id']}"[:100], value=D["_id"])
                for D in Docs if Text in D["prize"].lower() or Text in D["_id"].lower()][:25]

    async def Check(self, interaction: discord.Interaction) -> bool:
        if Staff(interaction.user):
            return True
        await interaction.response.send_message("Solo el staff con **Gestionar eventos**.", ephemeral=True)
        return False

    @sorteo.command(name="terminar", description="Termina un sorteo ya y elige ganadores")
    async def terminar(self, interaction: discord.Interaction, sorteo: str):
        if not await self.Check(interaction):
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        await interaction.followup.send(await self.End(sorteo.upper(), interaction.user.id), ephemeral=True)

    @terminar.autocomplete("sorteo")
    async def terminar_auto(self, interaction, current):
        return await self.Ids(interaction, current, ("active",))

    @sorteo.command(name="repetir", description="Elige otro ganador (o varios) entre quienes no ganaron")
    @app_commands.describe(cantidad="Cuántos ganadores nuevos (1 por defecto)")
    async def repetir(self, interaction: discord.Interaction, sorteo: str, cantidad: app_commands.Range[int, 1, 20] = 1):
        if not await self.Check(interaction):
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        New, Text = await self.Reroll(interaction.guild, sorteo.upper(), cantidad)
        await interaction.followup.send(Text, ephemeral=True, allowed_mentions=NONE)

    async def Reroll(self, guild: discord.Guild, gw_id: str, count: int) -> tuple[list[int], str]:
        Gw = await Db()[G.GIVEAWAYS].find_one({"_id": gw_id, "guild_id": guild.id})
        if not Gw or Gw["status"] != "ended":
            return [], "Solo se puede repetir un sorteo terminado."
        async with self.Lock(f"reroll:{Gw['_id']}"):
            Gw = await Db()[G.GIVEAWAYS].find_one({"_id": Gw["_id"]})
            Before = set(Gw.get("winners") or []) | set(Gw.get("rerolled") or [])
            New = G.Draw(await self.Pool(guild, Gw, Before), count)
            if not New:
                return [], "No queda nadie más que pueda ganar."
            Gw["rerolled"] = list(Gw.get("rerolled") or []) + list(Gw.get("winners") or [])
            Gw["winners"] = New
            await Db()[G.GIVEAWAYS].update_one({"_id": Gw["_id"]}, {"$set": {"winners": New, "rerolled": Gw["rerolled"]}})
        await self.Redraw(Gw)
        await self.AfterWin(guild, Gw, New)
        await self.Announce(guild, Gw, New, await Participants(Gw["_id"]), reroll=True)
        return New, "Nuevos ganadores: " + " ".join(f"<@{U}>" for U in New)

    @repetir.autocomplete("sorteo")
    async def repetir_auto(self, interaction, current):
        return await self.Ids(interaction, current, ("ended",))

    @sorteo.command(name="cancelar", description="Cancela un sorteo en curso y devuelve las entradas pagadas")
    async def cancelar(self, interaction: discord.Interaction, sorteo: str):
        if not await self.Check(interaction):
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        await interaction.followup.send(await self.Cancel(interaction.guild, sorteo.upper(), interaction.user.id), ephemeral=True)

    async def Cancel(self, guild: discord.Guild, gw_id: str, by: int) -> str:
        Gw = await Db()[G.GIVEAWAYS].find_one_and_update({"_id": gw_id, "guild_id": guild.id, "status": "active"},
                                                         {"$set": {"status": "cancelled", "ended_by": by}})
        if not Gw:
            return "Ese sorteo no está en curso."
        Gw["status"] = "cancelled"
        Refunded = 0
        for E in await Db()[G.ENTRIES].find({"giveaway": Gw["_id"], "paid": {"$gt": 0}}).to_list(length=None):
            Claimed = await Db()[G.ENTRIES].find_one_and_update({"_id": E["_id"], "paid": {"$gt": 0}}, {"$set": {"paid": 0, "refunded": E["paid"]}})
            if Claimed:
                await Refund(Gw["guild_id"], E["user_id"], E["paid"], Gw["prize"])
                Refunded += 1
        await self.Redraw(Gw)
        return f"Cancelado. Devolví la entrada a {Refunded} persona{'s' if Refunded != 1 else ''}."

    @cancelar.autocomplete("sorteo")
    async def cancelar_auto(self, interaction, current):
        return await self.Ids(interaction, current, ("active",))

    @sorteo.command(name="lista", description="Los sorteos en curso y los últimos terminados")
    async def lista(self, interaction: discord.Interaction):
        if not await self.Check(interaction):
            return
        Docs = await Db()[G.GIVEAWAYS].find({"guild_id": interaction.guild.id}).sort("created_at", -1).to_list(length=15)
        embed = discord.Embed(title="Sorteos", color=LOJI_RED)
        Lines = []
        for D in Docs:
            V = G.Values(D, await Participants(D["_id"]))
            Jump = f"https://discord.com/channels/{D['guild_id']}/{D['channel_id']}/{D['message_id']}"
            Lines.append(f"`{D['_id']}` [{discord.utils.escape_markdown(D['prize'][:60])}]({Jump}) · {V['estado']} · {V['fin']} · {V['participantes']} participantes")
        embed.description = "\n".join(Lines) or "Todavía no hay sorteos."
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @sorteo.command(name="participantes", description="Quién participa en un sorteo, con su suerte")
    async def participantes(self, interaction: discord.Interaction, sorteo: str):
        if not await self.Check(interaction):
            return
        Gw = await Db()[G.GIVEAWAYS].find_one({"_id": sorteo.upper(), "guild_id": interaction.guild.id})
        if not Gw:
            return await interaction.response.send_message("No encuentro ese sorteo.", ephemeral=True)
        Entries = await Db()[G.ENTRIES].find({"giveaway": Gw["_id"]}).sort("at", 1).to_list(length=None)
        Lines = []
        for E in Entries[:60]:
            Member = interaction.guild.get_member(E["user_id"])
            X = G.Weight({R.id for R in Member.roles}, Gw.get("bonuses") or [])[0] if Member else 0
            Lines.append(f"<@{E['user_id']}>" + (f" x{X:g}" if X and X != 1 else "") + ("" if Member else " (se fue)"))
        embed = discord.Embed(title=f"{Gw['prize'][:200]} · {len(Entries)} participantes", color=LOJI_RED)
        embed.description = " · ".join(Lines)[:4000] or "Nadie todavía."
        if len(Entries) > 60:
            embed.set_footer(text=f"y {len(Entries) - 60} más")
        await interaction.response.send_message(embed=embed, ephemeral=True, allowed_mentions=NONE)

    @participantes.autocomplete("sorteo")
    async def participantes_auto(self, interaction, current):
        return await self.Ids(interaction, current, ("active", "ended", "cancelled"))


async def setup(client: commands.Bot) -> None:
    await client.add_cog(Giveaways(client))
