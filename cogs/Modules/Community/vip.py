"""
VIP tiers (see core/vip.py): Ko-fi gives and takes the tier roles, LOJI makes the perks happen.

/vip beneficios · /vip rol crear|editar|dar|quitar|ver · /vip historico dar|quitar|ver · /vip voz · /vip mencion
/vip mascota · and with the Tenno credential: /vip regalar · /vip asociar · /vip transferir.
"""

import asyncio
import logging
import re
from datetime import timedelta

import discord
from discord import app_commands, ui
from discord.ext import commands, tasks

from core import vip
from core.community import Color, Store
from core.vip import MEMBERS, ORDER, TIERS, Aware, Now

logger = logging.getLogger(__name__)
LOJI_RED = discord.Color.from_rgb(150, 12, 18)
CHECK_MINUTES = 30
MAX_ICON_BYTES = 256 * 1024


def Db():
    from core.db import db

    return db


async def Settings(guild_id: int) -> dict:
    S = (await Store().Get(guild_id))["vip"]
    vip.Remember(guild_id, S)
    return S


def Key(guild_id: int, user_id: int) -> str:
    return f"{guild_id}:{user_id}"


async def GetDoc(guild_id: int, user_id: int) -> dict:
    return await Db()[MEMBERS].find_one({"_id": Key(guild_id, user_id)}) or {"_id": Key(guild_id, user_id), "guild_id": guild_id, "user_id": user_id}


async def Save(guild_id: int, user_id: int, changes: dict):
    await Db()[MEMBERS].update_one({"_id": Key(guild_id, user_id)}, {"$set": {"guild_id": guild_id, "user_id": user_id, **changes}}, upsert=True)


def Emojis(text: str, guild: discord.Guild | None) -> str:
    """:ESS_name: -> the server's emoji with that name (left as it is if there's none)."""
    if not text or not guild:
        return text or ""
    Named = {E.name: str(E) for E in guild.emojis}
    return re.sub(r"(?<![<\w]):(\w{2,32}):(?!\d)", lambda M: Named.get(M.group(1), M.group(0)), text)


def TierName(tier: str | None) -> str:
    return TIERS[tier]["name"] if tier else "ninguno"


async def MemberTier(member: discord.Member, s: dict | None = None) -> tuple[str | None, dict]:
    """(the tier whose perks they have now, including the 3-day margin, their VIP document)."""
    S = s or await Settings(member.guild.id)
    Doc = await GetDoc(member.guild.id, member.id)
    Tier, _, _ = vip.Effective(Doc, vip.Highest({R.id for R in member.roles}, S), Now())
    return Tier, Doc


async def Log(client, guild: discord.Guild, text: str):
    Icons = client.get_cog("BoosterIcons")
    if Icons:
        try:
            await Icons.Log(guild, text)
        except Exception:
            pass


# ---------------- what they have ----------------


async def StatusEmbed(member: discord.Member) -> discord.Embed:
    S = await Settings(member.guild.id)
    Tier, Doc = await MemberTier(member, S)
    Color_ = Color(S.get(f"color_{Tier}") or S["color"], 0xBBA896) if Tier else LOJI_RED
    embed = discord.Embed(color=Color_)
    embed.set_author(name=member.display_name, icon_url=member.display_avatar.url)
    if not Tier:
        embed.title = "Sin tier VIP"
        embed.description = "Todavía no tienes ningún tier. Mira la tienda" + (f" o [suscríbete en Ko-fi]({S['kofi']})" if S["kofi"] else "") + " ✦"
        if Doc.get("pets"):
            embed.add_field(name="🐾 Mascotas elegidas", value=f"{len(Doc['pets'])} (son tuyas para siempre)", inline=False)
        return embed
    T = TIERS[Tier]
    embed.title = Emojis(f"{T['emoji']} Tier {T['name']}", member.guild)
    Lines = []
    Dropped = Aware(Doc.get("dropped_at"))
    if Dropped:
        Lines.append(f"⚠️ Tu suscripción terminó o bajó: conservas todo hasta {discord.utils.format_dt(Dropped + vip.GRACE, 'R')}.")
    Gift = Doc.get("gift") or {}
    if Gift.get("until"):
        Lines.append(f"🎁 Es un regalo: termina {discord.utils.format_dt(Aware(Gift['until']), 'R')}.")
    embed.description = "\n".join(Lines) or None
    Role = member.guild.get_role(Doc.get("role") or 0)
    embed.add_field(
        name="🎭 Rol personalizado",
        value=(f"{Role.mention} · compartido con **{len(Doc.get('shares') or [])}/{T['share']}**" if Role else f"*Sin crear* · `/vip rol crear` (hasta {T['share']} personas)"),
        inline=False,
    )
    if T["historic"]:
        Historic = member.guild.get_role(S.get("historic_role") or 0)
        embed.add_field(name="📜 Rol Histórico", value=f"{Historic.mention if Historic else 'Histórico'} · dado a **{len(Doc.get('historic') or [])}/{T['historic']}** · `/vip historico`", inline=False)
    Voice = member.guild.get_channel(Doc.get("voice") or 0)
    embed.add_field(
        name="🔊 Canal de voz",
        value=(Voice.mention if Voice else "*Sin crear* · `/vip voz`") + (" · permanente" if T["voice"] == "perm" else " · se borra al quedar vacío"),
        inline=False,
    )
    if T["mention"]:
        M = Doc.get("mention") or {}
        embed.add_field(name="💬 Al mencionarte", value=(f"{M.get('emoji') or '—'} · {M.get('text') or '*sin respuesta*'}" if M else "*Sin configurar* · `/vip mencion`"), inline=False)
    Next = Aware(Doc.get("coins_at"))
    embed.add_field(
        name="🪙 Economía",
        value=f"**x{T['multiplier']:g}** de ingresos · **{T['coins']:,}** monedas cada mes".replace(",", ".")
        + (f" (las próximas {discord.utils.format_dt(Next + vip.MONTH, 'R')})" if Next else ""),
        inline=False,
    )
    Left = vip.PetsLeft(Doc, Tier)
    embed.add_field(name="🐾 Mascotas de tu elección", value=f"Elegidas **{len(Doc.get('pets') or [])}/{T['pets']}**" + (f" · te queda{'n' if Left != 1 else ''} **{Left}**: `/vip mascota`" if Left else ""), inline=False)
    if T["booster"]:
        embed.add_field(name="💎 Ventajas de booster", value="Iconos, colores degradados y suerte en el gacha, como un booster.", inline=False)
    embed.set_footer(text="Si cancelas, tienes 3 días de margen antes de perder tu rol personalizado y tu canal")
    return embed


class MeButton(ui.DynamicItem[ui.Button], template=r"vip:me"):
    def __init__(self):
        super().__init__(ui.Button(label="Mis beneficios", emoji="✨", style=discord.ButtonStyle.grey, custom_id="vip:me"))

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls()

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_message(embed=await StatusEmbed(interaction.user), ephemeral=True)


# ---------------- the shop message ----------------


def ShopView(guild: discord.Guild, s: dict) -> ui.LayoutView:
    View = ui.LayoutView(timeout=None)
    Head = ui.Container(accent_colour=Color(s["color"], 0xBBA896))
    if s["banner"]:
        Head.add_item(ui.MediaGallery(discord.MediaGalleryItem(s["banner"])))
    Intro = "\n".join(T for T in (Emojis(s["title"], guild), Emojis(s["text"], guild)) if T.strip())
    if Intro:
        Head.add_item(ui.TextDisplay(Intro))
    View.add_item(Head)
    for Tier in ORDER:
        T = TIERS[Tier]
        Box = ui.Container(accent_colour=Color(s.get(f"color_{Tier}") or s["color"], 0xBBA896))
        if s.get(f"banner_{Tier}"):
            Box.add_item(ui.MediaGallery(discord.MediaGalleryItem(s[f"banner_{Tier}"])))
        Role = guild.get_role(s.get(f"role_{Tier}") or 0)
        Box.add_item(ui.TextDisplay(Emojis(f"## {T['emoji']} {T['name']}\n**{s.get(f'price_{Tier}') or T['price']}**" + (f" · {Role.mention}" if Role else ""), guild)))
        Box.add_item(ui.TextDisplay(Emojis(s.get(f"text_{Tier}") or vip.TEXTS[Tier], guild)))
        if s["kofi"]:
            Box.add_item(ui.Separator(visible=False))
            Box.add_item(ui.ActionRow(ui.Button(label=f"Conseguir {T['name']}", emoji="💳", url=s["kofi"])))
        View.add_item(Box)
    Foot = ui.Container(accent_colour=Color(s["color"], 0xBBA896))
    if s["footer"]:
        Foot.add_item(ui.TextDisplay(Emojis(s["footer"], guild)))
    Buttons = [MeButton()] + ([ui.Button(label="Ko-fi", emoji="☕", url=s["kofi"])] if s["kofi"] else [])
    Foot.add_item(ui.ActionRow(*Buttons))
    View.add_item(Foot)
    return View


def TextLength(guild: discord.Guild, s: dict) -> int:
    """Discord allows 4000 characters of text in a whole Components V2 message."""
    Parts = [s["title"], s["text"], s["footer"]] + [s.get(f"text_{T}") or vip.TEXTS[T] for T in ORDER] + [f"## {TIERS[T]['emoji']} {TIERS[T]['name']}\n**{s.get(f'price_{T}') or TIERS[T]['price']}** · <@&000000000000000000>" for T in ORDER]
    return sum(len(Emojis(P, guild)) for P in Parts)


async def Publish(guild: discord.Guild, channel=None) -> str:
    S = await Settings(guild.id)
    Channel = channel or guild.get_channel(S["channel"] or 0)
    if not Channel:
        return "❌ Elige primero el canal de la tienda."
    Length = TextLength(guild, S)
    if Length > 4000:
        return f"❌ Los textos suman {Length} caracteres y Discord deja 4000 por mensaje. Acorta alguno."
    View = ShopView(guild, S)
    if S["message_id"] and S["channel"] == Channel.id:
        try:
            await Channel.get_partial_message(S["message_id"]).edit(view=View)
            return f"✅ Tienda actualizada en {Channel.mention}."
        except discord.NotFound:
            pass
        except discord.HTTPException as e:
            return f"❌ No pude editarla: {e.text or e}"
    try:
        Message = await Channel.send(view=View, allowed_mentions=discord.AllowedMentions.none())
    except discord.HTTPException as e:
        return f"❌ No pude publicar en {Channel.mention}: {e.text or e}"
    await Store().Set(guild.id, "vip", {"channel": Channel.id, "message_id": Message.id})
    return f"✅ Tienda publicada en {Channel.mention}."


# ---------------- the Tenno's credential ----------------


class Credential(ui.Modal, title="Credencial del Tenno"):
    def __init__(self, action, summary: str):
        super().__init__()
        self.action = action
        self.code = ui.TextInput(label="Credencial del Tenno", placeholder="Tu código", max_length=20)
        self.add_item(ui.TextDisplay(summary))
        self.add_item(self.code)

    async def on_submit(self, interaction: discord.Interaction):
        from core.mail.config import CheckCredential, Mail, MailError

        try:
            CheckCredential(interaction.guild.id, interaction.user.id, self.code.value.strip(), ("tenno",), await Mail().Get(interaction.guild.id))
        except MailError as e:
            return await interaction.response.send_message(f"🔒 {e}", ephemeral=True)
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            Note = await self.action(interaction)
        except Exception as e:
            logger.exception(f"[VIP] Tenno action failed: {e!r}")
            Note = f"❌ Algo falló: {e}"
        await interaction.followup.send(Note, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())


# ---------------- the cog ----------------


class Vip(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
        self.locks: dict[int, asyncio.Lock] = {}
        self.mentions: dict[int, dict[int, dict]] = {}  # guild -> user -> {"emoji", "text"} (Leyenda)
        self.cooldown: dict[tuple, float] = {}
        self.empty: dict[int, asyncio.Task] = {}  # temporary channel -> its pending deletion
        self.Check.start()

    async def cog_load(self):
        self.client.add_dynamic_items(MeButton)

    def cog_unload(self):
        self.Check.cancel()

    def Lock(self, user_id: int) -> asyncio.Lock:
        return self.locks.setdefault(user_id, asyncio.Lock())

    vip_ = app_commands.Group(name="vip", description="Tiers VIP: tus beneficios", guild_only=True)
    rol = app_commands.Group(name="rol", description="Tu rol personalizado", parent=vip_)
    historico = app_commands.Group(name="historico", description="El rol Histórico (Leyenda)", parent=vip_)

    # ---- tier changes ----

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        if {R.id for R in before.roles} == {R.id for R in after.roles}:
            return
        S = await Settings(after.guild.id)
        Roles = vip.TierRoles(S)
        if not Roles or not ({R.id for R in before.roles} ^ {R.id for R in after.roles}) & set(Roles):
            return
        try:
            async with self.Lock(after.id):
                await self.Sync(after.guild, after.id, after, S)
        except Exception as e:
            logger.warning(f"[VIP] Tier change for {after.id} failed: {e!r}")

    async def Sync(self, guild: discord.Guild, user_id: int, member: discord.Member | None, s: dict):
        """Brings one member's perks in line with their tier roles (welcome, margin, cleanup, monthly coins)."""
        Now_ = Now()
        Doc = await GetDoc(guild.id, user_id)
        if member and vip.GiftDue(Doc, Now_):
            await self.EndGift(guild, member, Doc, s)
        Current = vip.Highest({R.id for R in member.roles}, s) if member else None
        Before = Doc.get("tier")
        Tier, Dropped, Expired = vip.Effective(Doc, Current, Now_)
        Doc.update(tier=Tier, dropped_at=Dropped)
        await Save(guild.id, user_id, {"tier": Tier, "dropped_at": Dropped})
        if vip.Rank(Current) > vip.Rank(Before) and member:
            await self.Welcome(member, Current, s)
        if Dropped and member and not Doc.get("drop_warned"):
            await Save(guild.id, user_id, {"drop_warned": True})
            await self.Dm(member, f"⚠️ Tu tier **{TierName(Before)}** en **{guild.name}** terminó o bajó. Conservas todo durante **3 días** "
                                  f"({discord.utils.format_dt(Dropped + vip.GRACE, 'R')}); si vuelve la suscripción, no pierdes nada.")
            await Log(self.client, guild, f"⏳ <@{user_id}> perdió o bajó su tier **{TierName(Before)}** · 3 días de margen")
        if not Dropped:
            if Doc.get("drop_warned"):
                await Save(guild.id, user_id, {"drop_warned": False})
            await self.Apply(guild, Doc, Tier, s)
            if Expired:
                await Log(self.client, guild, f"📉 <@{user_id}> ahora tiene tier **{TierName(Tier)}** (pasaron los 3 días de margen)")
            await self.PayMonth(guild, user_id, Tier)  # not during the margin

    async def Welcome(self, member: discord.Member, tier: str, s: dict):
        T = TIERS[tier]
        embed = discord.Embed(title=Emojis(f"{T['emoji']} ¡Ahora eres {T['name']}!", member.guild), color=Color(s.get(f"color_{tier}") or s["color"], 0xBBA896))
        embed.description = (
            f"Gracias por apoyar **{member.guild.name}** ✦ Tus beneficios ya están activos.\n\n"
            f"🎭 `/vip rol crear` · tu rol personalizado (hasta **{T['share']}** personas con `/vip rol dar`)\n"
            f"🔊 `/vip voz` · tu canal de voz{' permanente' if T['voice'] == 'perm' else ''}\n"
            f"🐾 `/vip mascota` · elige **{T['pets']}** mascota{'s' if T['pets'] != 1 else ''} (se quedan contigo)\n"
            f"🪙 **x{T['multiplier']:g}** de ingresos y **{T['coins']:,}** monedas cada mes\n".replace(",", ".")
            + ("📜 `/vip historico dar` · el rol Histórico para hasta **8** personas\n💬 `/vip mencion` · tu reacción y respuesta cuando te mencionan\n" if tier == "leyenda" else "")
            + ("💎 Ventajas de booster: iconos, colores y suerte en el gacha\n" if T["booster"] else "")
            + "\n✨ `/vip beneficios` para ver todo lo que tienes."
        )
        if member.guild.icon:
            embed.set_thumbnail(url=member.guild.icon.url)
        await self.Dm(member, None, embed)
        await Log(self.client, member.guild, f"✨ {member.mention} ahora tiene tier **{T['name']}**")

    async def Dm(self, member: discord.Member, text: str | None, embed: discord.Embed | None = None):
        try:
            await member.send(content=text, embed=embed)
        except discord.HTTPException:
            pass

    async def PayMonth(self, guild: discord.Guild, user_id: int, tier: str | None):
        """The tier's coins, once every 30 days (atomic: never paid twice)."""
        if not tier:
            return
        from core.bot.Module import ModuleCheck
        from core.economy.constants import CREATED, MODULE
        from core.economy.service import Economy

        if not await ModuleCheck(guild.id, MODULE):
            return
        Now_ = Now()
        Taken = await Db()[MEMBERS].find_one_and_update(
            {"_id": Key(guild.id, user_id), "$or": [{"coins_at": None}, {"coins_at": {"$exists": False}}, {"coins_at": {"$lte": Now_ - vip.MONTH}}]},
            {"$set": {"coins_at": Now_}},
        )
        if not Taken:
            return
        Amount = TIERS[tier]["coins"]
        try:
            await Economy().Add(guild.id, user_id, Amount, f"Tier {TIERS[tier]['name']} (mensual)", kind=CREATED, ref="vip")
        except Exception as e:
            await Db()[MEMBERS].update_one({"_id": Key(guild.id, user_id)}, {"$set": {"coins_at": Taken.get("coins_at")}})
            return logger.warning(f"[VIP] Monthly coins for {user_id} failed: {e!r}")
        await Log(self.client, guild, f"🪙 <@{user_id}> recibió **{Amount:,}** monedas de su tier {TIERS[tier]['name']}".replace(",", "."))

    async def Apply(self, guild: discord.Guild, doc: dict, tier: str | None, s: dict):
        """Keeps what their tier allows: shares over the limit go (last added first); no tier = no custom role or channel."""
        T = TIERS[tier] if tier else None
        Changes = {}
        Role = guild.get_role(doc.get("role") or 0)
        if doc.get("role") and not Role:
            Changes.update(role=None, shares=[])
        elif Role and not T:
            try:
                await Role.delete(reason="VIP: ya no tiene tier")
            except discord.HTTPException as e:
                logger.warning(f"[VIP] Couldn't delete role {Role.id}: {e}")
            Changes.update(role=None, shares=[])
        elif Role:
            Kept, Removed = vip.Trim(doc.get("shares") or [], T["share"])
            for Id in Removed:
                Member = guild.get_member(Id)
                if Member and Role in Member.roles:
                    try:
                        await Member.remove_roles(Role, reason="VIP: el dueño bajó de tier")
                    except discord.HTTPException:
                        pass
            if Removed:
                Changes["shares"] = Kept
        Historic = guild.get_role(s.get("historic_role") or 0)
        Kept, Removed = vip.Trim(doc.get("historic") or [], T["historic"] if T else 0)
        if Removed:
            Others = {I for D in await Db()[MEMBERS].find({"guild_id": guild.id, "_id": {"$ne": doc["_id"]}}).to_list(length=None) for I in D.get("historic") or []}
            for Id in Removed:
                Member = guild.get_member(Id)
                if Historic and Member and Historic in Member.roles and Id not in Others:
                    try:
                        await Member.remove_roles(Historic, reason="VIP: quien lo dio ya no es Leyenda")
                    except discord.HTTPException:
                        pass
            Changes["historic"] = Kept
        Voice = guild.get_channel(doc.get("voice") or 0)
        if doc.get("voice") and not Voice:
            Changes["voice"] = None
        elif Voice and not T:
            await self.DeleteVoice(Voice, "VIP: ya no tiene tier")
            Changes["voice"] = None
        elif Voice and T["voice"] == "temp" and not Voice.members:
            self.ScheduleEmpty(Voice, s)
        if Changes:
            doc.update(Changes)
            await Save(guild.id, doc["user_id"], Changes)

    # ---- gifts ----

    async def EndGift(self, guild: discord.Guild, member: discord.Member, doc: dict, s: dict):
        Gift = doc.get("gift") or {}
        Role = guild.get_role(s.get(f"role_{Gift.get('tier')}") or 0)
        if Role and Role in member.roles:
            try:
                await member.remove_roles(Role, reason="VIP: terminó el regalo")
            except discord.HTTPException as e:
                return logger.warning(f"[VIP] Couldn't end gift for {member.id}: {e}")
        doc["gift"] = None
        await Save(guild.id, member.id, {"gift": None})
        await Log(self.client, guild, f"🎁 Terminó el regalo de {member.mention} ({TierName(Gift.get('tier'))})")

    # ---- the periodic check ----

    @tasks.loop(minutes=CHECK_MINUTES)
    async def Check(self):
        for Guild in self.client.guilds:
            try:
                await self.CheckGuild(Guild)
            except Exception as e:
                logger.exception(f"[VIP] Check failed in {Guild.id}: {e!r}")

    @Check.before_loop
    async def BeforeCheck(self):
        await self.client.wait_until_ready()

    async def CheckGuild(self, guild: discord.Guild):
        S = await Settings(guild.id)
        Roles = vip.TierRoles(S)
        Docs = await Db()[MEMBERS].find({"guild_id": guild.id}).to_list(length=None)
        if not Roles and not Docs:
            return
        if not guild.chunked:
            await guild.chunk()
        Ids = {D["user_id"] for D in Docs}
        for RoleId in Roles:
            Role = guild.get_role(RoleId)
            Ids |= {M.id for M in (Role.members if Role else []) if not M.bot}
        Mentions = {}
        for Id in Ids:
            async with self.Lock(Id):
                await self.Sync(guild, Id, guild.get_member(Id), S)
            Doc = await GetDoc(guild.id, Id)
            if (Doc.get("mention") or {}) and Doc.get("tier") == "leyenda":
                Mentions[Id] = Doc["mention"]
        self.mentions[guild.id] = Mentions

    # ---- voice ----

    def ScheduleEmpty(self, channel, s: dict):
        Old = self.empty.get(channel.id)
        if Old and not Old.done():
            return
        self.empty[channel.id] = asyncio.create_task(self.DeleteWhenEmpty(channel, int(s.get("temp_minutes") or 5)))

    async def DeleteWhenEmpty(self, channel, minutes: int):
        try:
            await asyncio.sleep(minutes * 60)
            Fresh = channel.guild.get_channel(channel.id)
            if Fresh and not Fresh.members:
                Doc = await Db()[MEMBERS].find_one({"guild_id": channel.guild.id, "voice": channel.id})
                if Doc and vip.TIERS.get(Doc.get("tier") or "", {}).get("voice") == "perm":
                    return  # upgraded meanwhile
                await self.DeleteVoice(Fresh, "VIP: canal temporal vacío")
                await Db()[MEMBERS].update_many({"guild_id": channel.guild.id, "voice": channel.id}, {"$set": {"voice": None}})
        except asyncio.CancelledError:
            pass
        finally:
            self.empty.pop(channel.id, None)

    async def DeleteVoice(self, channel, reason: str):
        try:
            await channel.delete(reason=reason)
        except discord.HTTPException as e:
            logger.warning(f"[VIP] Couldn't delete voice channel {channel.id}: {e}")

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        if before.channel == after.channel:
            return
        if after.channel:  # someone came back: the pending deletion is off
            Task = self.empty.get(after.channel.id)
            if Task and not Task.done():
                Task.cancel()
        Left = before.channel
        if not Left or Left.members:
            return
        Doc = await Db()[MEMBERS].find_one({"guild_id": member.guild.id, "voice": Left.id})
        if Doc and TIERS.get(Doc.get("tier") or "", {}).get("voice") != "perm":
            self.ScheduleEmpty(Left, await Settings(member.guild.id))

    # ---- the auto reaction and reply (Leyenda) ----

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot or not message.mentions:
            return
        Configured = self.mentions.get(message.guild.id) or {}
        if not Configured:
            return
        Loop = asyncio.get_running_loop().time()
        for Person in message.mentions:
            Config = Configured.get(Person.id)
            if not Config or Person.id == message.author.id or vip.MemberTier(Person) != "leyenda":
                continue
            Key_ = (Person.id, message.channel.id)
            if Loop - self.cooldown.get(Key_, -1e9) < vip.MENTION_COOLDOWN:
                continue
            self.cooldown[Key_] = Loop
            if Config.get("emoji"):
                try:
                    await message.add_reaction(Config["emoji"])
                except discord.HTTPException:
                    pass
            if Config.get("text"):
                try:
                    await message.reply(Config["text"], mention_author=False, allowed_mentions=discord.AllowedMentions.none())
                except discord.HTTPException:
                    pass

    # ================= commands =================

    async def Need(self, interaction: discord.Interaction, minimum: str = "icono") -> tuple[str | None, dict, dict]:
        """(tier, doc, settings); tier None (and a message sent) when they can't use it."""
        S = await Settings(interaction.guild.id)
        Tier, Doc = await MemberTier(interaction.user, S)
        if vip.Rank(Tier) < vip.Rank(minimum):
            Needed = TIERS[minimum]["name"]
            await interaction.followup.send(
                f"💎 Esto es para el tier **{Needed}**" + (" o superior" if minimum != "leyenda" else "") + ". Mira la tienda" + (f" o [Ko-fi]({S['kofi']})" if S["kofi"] else "") + ".",
                ephemeral=True,
            )
            return None, Doc, S
        return Tier, Doc, S

    @vip_.command(name="beneficios", description="Mira tu tier y todo lo que tienes")
    async def beneficios(self, interaction: discord.Interaction):
        await interaction.response.send_message(embed=await StatusEmbed(interaction.user), ephemeral=True)

    # ---- custom role ----

    async def IconBytes(self, interaction: discord.Interaction, icono: discord.Attachment | None, emoji: str | None) -> bytes | str | None:
        if icono:
            if icono.size > MAX_ICON_BYTES or not (icono.content_type or "").startswith("image/"):
                raise ValueError("El ícono tiene que ser una imagen PNG o JPG de menos de 256 KB.")
            return await icono.read()
        if emoji:
            Emoji = discord.PartialEmoji.from_str(emoji.strip())
            if Emoji.id:
                return await Emoji.read()
            return Emoji.name
        return None

    @rol.command(name="crear", description="Crea tu rol personalizado (nombre, color y, si quieres, degradado e ícono)")
    @app_commands.describe(nombre="Nombre del rol", color="Color en hex, por ejemplo #E3C567", color2="Segundo color para un degradado (opcional)",
                           icono="Imagen para el ícono (PNG/JPG, menos de 256 KB)", emoji="O un emoji como ícono")
    async def rol_crear(self, interaction: discord.Interaction, nombre: app_commands.Range[str, 1, 100], color: str,
                        color2: str | None = None, icono: discord.Attachment | None = None, emoji: str | None = None):
        await interaction.response.defer(ephemeral=True, thinking=True)
        Tier, Doc, S = await self.Need(interaction)
        if not Tier:
            return
        Guild, Member = interaction.guild, interaction.user
        if Guild.get_role(Doc.get("role") or 0):
            return await interaction.followup.send("Ya tienes un rol personalizado: cámbialo con `/vip rol editar`.", ephemeral=True)
        try:
            First, Second = vip.ParseColor(color), vip.ParseColor(color2)
            Icon = await self.IconBytes(interaction, icono, emoji)
        except ValueError as e:
            return await interaction.followup.send(f"❌ {e if str(e) != 'color' else 'El color va en hex, por ejemplo `#E3C567`.'}", ephemeral=True)
        Kwargs = {"name": nombre, "colour": discord.Colour(First or 0), "reason": f"VIP: rol personalizado de {Member}"}
        Notes = []
        if Second is not None:
            Kwargs["secondary_colour"] = discord.Colour(Second)
        if Icon is not None:
            if "ROLE_ICONS" in Guild.features:
                Kwargs["display_icon"] = Icon
            else:
                Notes.append("El servidor no tiene íconos de rol desbloqueados: lo creé sin ícono.")
        async with self.Lock(Member.id):
            try:
                Role = await Guild.create_role(**Kwargs)
            except discord.HTTPException as e:
                if "secondary_colour" not in Kwargs:
                    return await interaction.followup.send(f"❌ No pude crear el rol: {e.text or e}", ephemeral=True)
                Kwargs.pop("secondary_colour")
                Notes.append("Discord no aceptó el degradado: lo creé con un solo color.")
                try:
                    Role = await Guild.create_role(**Kwargs)
                except discord.HTTPException as e2:
                    return await interaction.followup.send(f"❌ No pude crear el rol: {e2.text or e2}", ephemeral=True)
            Anchor = Guild.get_role(S.get("anchor") or 0)
            Position = vip.AnchorPosition(Anchor.position if Anchor else None, Guild.me.top_role.position)
            if Position:
                try:
                    await Role.edit(position=Position, reason="VIP: debajo del rol ancla")
                except discord.HTTPException:
                    Notes.append("No pude moverlo a su sitio en la lista de roles.")
            try:
                await Member.add_roles(Role, reason="VIP: su rol personalizado")
            except discord.HTTPException:
                pass
            await Save(Guild.id, Member.id, {"role": Role.id, "shares": []})
        await interaction.followup.send(f"✨ Creado {Role.mention}. Compártelo con `/vip rol dar` (hasta **{TIERS[Tier]['share']}** personas)." + "".join(f"\n-# {N}" for N in Notes), ephemeral=True)
        await Log(self.client, Guild, f"🎭 {Member.mention} creó su rol {Role.mention}")

    @rol.command(name="editar", description="Cambia el nombre, el color, el degradado o el ícono de tu rol")
    @app_commands.describe(nombre="Nuevo nombre", color="Nuevo color (hex)", color2="Segundo color del degradado («no» para quitarlo)",
                           icono="Nueva imagen para el ícono", emoji="O un emoji como ícono («no» para quitarlo)")
    async def rol_editar(self, interaction: discord.Interaction, nombre: app_commands.Range[str, 1, 100] | None = None, color: str | None = None,
                         color2: str | None = None, icono: discord.Attachment | None = None, emoji: str | None = None):
        await interaction.response.defer(ephemeral=True, thinking=True)
        Tier, Doc, S = await self.Need(interaction)
        if not Tier:
            return
        Role = interaction.guild.get_role(Doc.get("role") or 0)
        if not Role:
            return await interaction.followup.send("Todavía no tienes rol: créalo con `/vip rol crear`.", ephemeral=True)
        Kwargs = {}
        try:
            if nombre:
                Kwargs["name"] = nombre
            if color:
                Kwargs["colour"] = discord.Colour(vip.ParseColor(color) or 0)
            if color2:
                Kwargs["secondary_colour"] = None if color2.strip().lower() == "no" else discord.Colour(vip.ParseColor(color2) or 0)
            if emoji and emoji.strip().lower() == "no":
                Kwargs["display_icon"] = None
            else:
                Icon = await self.IconBytes(interaction, icono, emoji)
                if Icon is not None:
                    Kwargs["display_icon"] = Icon
        except ValueError as e:
            return await interaction.followup.send(f"❌ {e if str(e) != 'color' else 'El color va en hex, por ejemplo `#E3C567`.'}", ephemeral=True)
        if not Kwargs:
            return await interaction.followup.send("Dime qué quieres cambiar.", ephemeral=True)
        try:
            await Role.edit(**Kwargs, reason=f"VIP: {interaction.user} editó su rol")
        except discord.HTTPException as e:
            return await interaction.followup.send(f"❌ No pude editarlo: {e.text or e}", ephemeral=True)
        await interaction.followup.send(f"✅ {Role.mention} actualizado.", ephemeral=True)

    async def Share(self, interaction: discord.Interaction, miembro: discord.Member, give: bool, field: str):
        """Gives or takes the custom role (field "shares") or the Histórico role (field "historic")."""
        await interaction.response.defer(ephemeral=True, thinking=True)
        Tier, Doc, S = await self.Need(interaction, "leyenda" if field == "historic" else "icono")
        if not Tier:
            return
        Guild, Owner = interaction.guild, interaction.user
        Role = Guild.get_role((S.get("historic_role") if field == "historic" else Doc.get("role")) or 0)
        if not Role:
            return await interaction.followup.send("Ese rol no está configurado todavía." if field == "historic" else "Todavía no tienes rol: créalo con `/vip rol crear`.", ephemeral=True)
        if miembro.bot or miembro.id == Owner.id:
            return await interaction.followup.send("❌ Elige a otra persona.", ephemeral=True)
        Limit = TIERS[Tier]["historic" if field == "historic" else "share"]
        async with self.Lock(Owner.id):
            Doc = await GetDoc(Guild.id, Owner.id)
            People = list(Doc.get(field) or [])
            if give:
                if miembro.id in People:
                    return await interaction.followup.send(f"{miembro.mention} ya lo tiene.", ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
                if len(People) >= Limit:
                    return await interaction.followup.send(f"❌ Ya lo diste a **{Limit}** personas, tu máximo. Quítaselo a alguien primero.", ephemeral=True)
                try:
                    await miembro.add_roles(Role, reason=f"VIP: se lo dio {Owner}")
                except discord.HTTPException as e:
                    return await interaction.followup.send(f"❌ No pude dárselo: {e.text or e}", ephemeral=True)
                People.append(miembro.id)
                Note = f"✅ {miembro.mention} ahora tiene {Role.mention} · **{len(People)}/{Limit}**"
            else:
                if miembro.id not in People:
                    return await interaction.followup.send(f"{miembro.mention} no lo tiene por ti.", ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
                People.remove(miembro.id)
                Others = set()
                if field == "historic":
                    Others = {I for D in await Db()[MEMBERS].find({"guild_id": Guild.id, "_id": {"$ne": Doc["_id"]}}).to_list(length=None) for I in D.get("historic") or []}
                if miembro.id not in Others:
                    try:
                        await miembro.remove_roles(Role, reason=f"VIP: se lo quitó {Owner}")
                    except discord.HTTPException:
                        pass
                Note = f"🗑️ Le quitaste {Role.mention} a {miembro.mention} · **{len(People)}/{Limit}**"
            await Save(Guild.id, Owner.id, {field: People})
        await interaction.followup.send(Note, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    @rol.command(name="dar", description="Dale tu rol personalizado a alguien")
    async def rol_dar(self, interaction: discord.Interaction, miembro: discord.Member):
        await self.Share(interaction, miembro, True, "shares")

    @rol.command(name="quitar", description="Quítale tu rol personalizado a alguien")
    async def rol_quitar(self, interaction: discord.Interaction, miembro: discord.Member):
        await self.Share(interaction, miembro, False, "shares")

    @rol.command(name="ver", description="Quién tiene tu rol personalizado")
    async def rol_ver(self, interaction: discord.Interaction):
        await self.ShowShares(interaction, "shares")

    @historico.command(name="dar", description="Dale el rol Histórico a alguien (Leyenda)")
    async def historico_dar(self, interaction: discord.Interaction, miembro: discord.Member):
        await self.Share(interaction, miembro, True, "historic")

    @historico.command(name="quitar", description="Quítale el rol Histórico a alguien")
    async def historico_quitar(self, interaction: discord.Interaction, miembro: discord.Member):
        await self.Share(interaction, miembro, False, "historic")

    @historico.command(name="ver", description="A quién le diste el rol Histórico")
    async def historico_ver(self, interaction: discord.Interaction):
        await self.ShowShares(interaction, "historic")

    async def ShowShares(self, interaction: discord.Interaction, field: str):
        await interaction.response.defer(ephemeral=True)
        Tier, Doc, S = await self.Need(interaction, "leyenda" if field == "historic" else "icono")
        if not Tier:
            return
        Role = interaction.guild.get_role((S.get("historic_role") if field == "historic" else Doc.get("role")) or 0)
        Limit = TIERS[Tier]["historic" if field == "historic" else "share"]
        People = Doc.get(field) or []
        embed = discord.Embed(title=f"{'📜' if field == 'historic' else '🎭'} {Role.name if Role else 'Tu rol'} · {len(People)}/{Limit}",
                              color=Role.colour if Role and Role.colour.value else LOJI_RED)
        embed.description = "\n".join(f"`{I}.` <@{P}>" for I, P in enumerate(People, 1)) or "*Nadie todavía.*"
        embed.set_footer(text="Si bajas de tier, se quitan primero los últimos que añadiste")
        await interaction.followup.send(embed=embed, ephemeral=True)

    # ---- voice ----

    @vip_.command(name="voz", description="Crea tu canal de voz en la categoría VIP (o cámbiale el nombre)")
    @app_commands.describe(nombre="Nombre del canal (opcional)")
    async def voz(self, interaction: discord.Interaction, nombre: app_commands.Range[str, 1, 90] | None = None):
        await interaction.response.defer(ephemeral=True, thinking=True)
        Tier, Doc, S = await self.Need(interaction)
        if not Tier:
            return
        Guild, Member = interaction.guild, interaction.user
        Category = Guild.get_channel(S.get("category") or 0)
        if not isinstance(Category, discord.CategoryChannel):
            return await interaction.followup.send("❌ El staff todavía no ha elegido la categoría VIP.", ephemeral=True)
        Name = f"✦ {nombre or Member.display_name}"[:100]
        async with self.Lock(Member.id):
            Existing = Guild.get_channel(Doc.get("voice") or 0)
            if Existing:
                if nombre:
                    try:
                        await Existing.edit(name=Name, reason="VIP: nuevo nombre")
                    except discord.HTTPException as e:
                        return await interaction.followup.send(f"❌ No pude renombrarlo: {e.text or e}", ephemeral=True)
                    return await interaction.followup.send(f"✅ Ahora se llama {Existing.mention}.", ephemeral=True)
                return await interaction.followup.send(f"Tu canal es {Existing.mention}.", ephemeral=True)
            Overwrites = dict(Category.overwrites)
            Overwrites[Member] = discord.PermissionOverwrite(view_channel=True, connect=True, speak=True, stream=True, manage_channels=True, move_members=True)
            try:
                Channel = await Guild.create_voice_channel(Name, category=Category, overwrites=Overwrites, reason=f"VIP: canal de {Member}")
            except discord.HTTPException as e:
                return await interaction.followup.send(f"❌ No pude crearlo: {e.text or e}", ephemeral=True)
            await Save(Guild.id, Member.id, {"voice": Channel.id})
        if Member.voice and Member.voice.channel:
            try:
                await Member.move_to(Channel)
            except discord.HTTPException:
                pass
        Temp = TIERS[Tier]["voice"] == "temp"
        if Temp and not Channel.members:
            self.ScheduleEmpty(Channel, S)
        await interaction.followup.send(
            f"🔊 Listo: {Channel.mention}." + (f"\n-# Es temporal: se borra si queda vacío {S.get('temp_minutes') or 5} min. Vuelve a crearlo cuando quieras." if Temp else "\n-# Es tuyo y permanente."),
            ephemeral=True,
        )

    # ---- mention (Leyenda) ----

    @vip_.command(name="mencion", description="Tu reacción y respuesta automática cuando te mencionan (Leyenda)")
    @app_commands.describe(emoji="Emoji con el que reacciono (vacío = ninguno)", texto="Lo que respondo (vacío = nada)")
    async def mencion(self, interaction: discord.Interaction, emoji: str | None = None, texto: app_commands.Range[str, 1, 200] | None = None):
        await interaction.response.defer(ephemeral=True, thinking=True)
        Tier, Doc, S = await self.Need(interaction, "leyenda")
        if not Tier:
            return
        Emoji = None
        if emoji:
            try:
                Parsed = discord.PartialEmoji.from_str(emoji.strip())
                if Parsed.id and not interaction.client.get_emoji(Parsed.id):
                    return await interaction.followup.send("❌ No puedo usar ese emoji: tiene que ser de este servidor o uno normal.", ephemeral=True)
                Emoji = str(Parsed)
            except Exception:
                return await interaction.followup.send("❌ Ese emoji no es válido.", ephemeral=True)
        Config = {"emoji": Emoji, "text": (texto or "").strip() or None} if (Emoji or texto) else None
        await Save(interaction.guild.id, interaction.user.id, {"mention": Config})
        Mine = self.mentions.setdefault(interaction.guild.id, {})
        if Config:
            Mine[interaction.user.id] = Config
            await interaction.followup.send(f"✅ Cuando te mencionen: {Config['emoji'] or 'sin reacción'} · {Config['text'] or 'sin respuesta'}\n-# Como mucho una vez por minuto en cada canal.", ephemeral=True)
        else:
            Mine.pop(interaction.user.id, None)
            await interaction.followup.send("🗑️ Quitado: ya no reacciono ni respondo cuando te mencionan.", ephemeral=True)

    # ---- pets ----

    async def PetChoices(self, interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
        from core.economy.registry import Eco

        try:
            Species = await Eco().pets.AllSpecies(interaction.guild.id)
        except Exception:
            return []
        Text = (current or "").lower()
        Out = [S for S in Species if S.get("enabled", True) and not S.get("exclusive") and Text in S["name"].lower()]
        return [app_commands.Choice(name=f"{S['name']} · {S['rarity']}"[:100], value=S["species_id"]) for S in Out[:25]]

    @vip_.command(name="mascota", description="Elige una mascota (las tuyas se quedan contigo para siempre)")
    @app_commands.describe(especie="La mascota que quieres")
    async def mascota(self, interaction: discord.Interaction, especie: str):
        from core.economy.config import EcoConfig
        from core.economy.pets import PetError
        from core.economy.registry import Eco

        await interaction.response.defer(ephemeral=True, thinking=True)
        Tier, Doc, S = await self.Need(interaction)
        if not Tier:
            return
        Guild, Member = interaction.guild, interaction.user
        async with self.Lock(Member.id):
            Doc = await GetDoc(Guild.id, Member.id)
            if not vip.PetsLeft(Doc, Tier):
                return await interaction.followup.send(f"Ya elegiste tus **{TIERS[Tier]['pets']}** mascota{'s' if TIERS[Tier]['pets'] != 1 else ''} 🐾", ephemeral=True)
            Species = await Eco().pets.GetSpecies(Guild.id, especie)
            if not Species or not Species.get("enabled", True) or Species.get("exclusive"):
                return await interaction.followup.send("❌ Elige una mascota de la lista.", ephemeral=True)
            if await Eco().pets.pets.find_one({"guild_id": Guild.id, "user_id": Member.id, "species_id": especie}):
                return await interaction.followup.send(f"Ya tienes **{Species['name']}**: elige otra.", ephemeral=True)
            try:
                Pet, _ = await Eco().pets.Grant(Guild.id, Member.id, especie, "vip", await EcoConfig().Get(Guild.id))
            except PetError as e:
                return await interaction.followup.send(f"❌ {e}", ephemeral=True)
            Picks = list(Doc.get("pets") or []) + [especie]
            await Save(Guild.id, Member.id, {"pets": Picks})
        Left = TIERS[Tier]["pets"] - len(Picks)
        await interaction.followup.send(f"🐾 **{Species['name']}** es tuya para siempre." + (f" Te queda{'n' if Left != 1 else ''} **{Left}** por elegir." if Left > 0 else "") + "\n-# Mírala con `/mascota ver`.", ephemeral=True)
        await Log(self.client, Guild, f"🐾 {Member.mention} eligió **{Species['name']}** con su tier")

    @mascota.autocomplete("especie")
    async def mascota_auto(self, interaction: discord.Interaction, current: str):
        return await self.PetChoices(interaction, current)

    # ---- the Tenno ----

    @vip_.command(name="regalar", description="Regala un tier por unos días (credencial del Tenno). 0 días = quitar el regalo")
    @app_commands.describe(miembro="A quién", tier="Qué tier", dias="Cuántos días (0 = quitar el regalo)")
    @app_commands.choices(tier=[app_commands.Choice(name=TIERS[T]["name"], value=T) for T in ORDER])
    async def regalar(self, interaction: discord.Interaction, miembro: discord.Member, tier: str, dias: app_commands.Range[int, 0, 365]):
        async def Do(i: discord.Interaction) -> str:
            S = await Settings(i.guild.id)
            Role = i.guild.get_role(S.get(f"role_{tier}") or 0)
            if not Role:
                return "❌ Ese tier no tiene rol configurado."
            async with self.Lock(miembro.id):
                Doc = await GetDoc(i.guild.id, miembro.id)
                if dias == 0:
                    if not (Doc.get("gift") or {}).get("tier"):
                        return f"{miembro.mention} no tiene ningún regalo."
                    await self.EndGift(i.guild, miembro, Doc, S)
                    return f"🗑️ Quitado el regalo de {miembro.mention}."
                Until = Now() + timedelta(days=dias)
                try:
                    await miembro.add_roles(Role, reason=f"VIP: regalo de {i.user} ({dias} días)")
                except discord.HTTPException as e:
                    return f"❌ No pude darle el rol: {e.text or e}"
                await Save(i.guild.id, miembro.id, {"gift": {"tier": tier, "until": Until, "by": i.user.id}})
            await Log(self.client, i.guild, f"🎁 {i.user.mention} regaló **{TIERS[tier]['name']}** a {miembro.mention} durante {dias} días")
            return f"🎁 {miembro.mention} tiene **{TIERS[tier]['name']}** hasta {discord.utils.format_dt(Until, 'f')}. Se lo quito solo al terminar."

        Summary = (f"Quitar el regalo de **{miembro.display_name}**." if dias == 0 else f"Regalar **{TIERS[tier]['name']}** a **{miembro.display_name}** durante **{dias}** día{'s' if dias != 1 else ''}.")
        await interaction.response.send_modal(Credential(Do, Summary))

    @vip_.command(name="asociar", description="Vincula un rol que ya existe como el rol personalizado de alguien (Tenno)")
    @app_commands.describe(rol="El rol personalizado", dueno="Su dueño")
    async def asociar(self, interaction: discord.Interaction, rol: discord.Role, dueno: discord.Member):
        async def Do(i: discord.Interaction) -> str:
            if rol.managed or rol.is_default() or rol >= i.guild.me.top_role:
                return "❌ No puedo gestionar ese rol (es automático o está por encima del mío)."
            S = await Settings(i.guild.id)
            if rol.id in vip.TierRoles(S) or rol.id == S.get("historic_role"):
                return "❌ Ese es un rol de tier o el Histórico, no un rol personalizado."
            async with self.Lock(dueno.id):
                await Db()[MEMBERS].update_many({"guild_id": i.guild.id, "role": rol.id}, {"$set": {"role": None, "shares": []}})
                Doc = await GetDoc(i.guild.id, dueno.id)
                Old = i.guild.get_role(Doc.get("role") or 0)
                if Old and Old != rol:
                    return f"❌ {dueno.mention} ya tiene otro rol personalizado ({Old.mention}). Transfiérelo o bórralo antes."
                Shares = [M.id for M in rol.members if M.id != dueno.id and not M.bot]
                if rol not in dueno.roles:
                    try:
                        await dueno.add_roles(rol, reason="VIP: rol asociado")
                    except discord.HTTPException:
                        pass
                await Save(i.guild.id, dueno.id, {"role": rol.id, "shares": Shares})
            Tier, _ = await MemberTier(dueno, S)
            Limit = TIERS[Tier]["share"] if Tier else 0
            Note = f"✅ {rol.mention} ahora es el rol personalizado de {dueno.mention} · lo tienen **{len(Shares)}** personas más."
            if not Tier:
                Note += "\n⚠️ No tiene tier: en la próxima revisión (≤30 min) el rol se borraría. Dale un tier o regálaselo."
            elif len(Shares) > Limit:
                Note += f"\n⚠️ Su tier permite {Limit}: en la próxima revisión se quitará a los últimos de la lista."
            return Note

        await interaction.response.send_modal(Credential(Do, f"Asociar **@{rol.name}** como rol personalizado de **{dueno.display_name}**."))

    @vip_.command(name="transferir", description="Pasa un rol personalizado a otro dueño (Tenno)")
    @app_commands.describe(rol="El rol personalizado", dueno="El nuevo dueño")
    async def transferir(self, interaction: discord.Interaction, rol: discord.Role, dueno: discord.Member):
        async def Do(i: discord.Interaction) -> str:
            Old = await Db()[MEMBERS].find_one({"guild_id": i.guild.id, "role": rol.id})
            if not Old:
                return "❌ Ese rol no es el personalizado de nadie. Usa `/vip asociar`."
            if Old["user_id"] == dueno.id:
                return f"{dueno.mention} ya es su dueño."
            New = await GetDoc(i.guild.id, dueno.id)
            if i.guild.get_role(New.get("role") or 0):
                return f"❌ {dueno.mention} ya tiene un rol personalizado."
            Shares = [P for P in (Old.get("shares") or []) if P != dueno.id]
            Shares.insert(0, Old["user_id"])  # the old owner keeps it, as one of the people who has it
            await Save(i.guild.id, Old["user_id"], {"role": None, "shares": []})
            await Save(i.guild.id, dueno.id, {"role": rol.id, "shares": Shares})
            if rol not in dueno.roles:
                try:
                    await dueno.add_roles(rol, reason="VIP: rol transferido")
                except discord.HTTPException:
                    pass
            S = await Settings(i.guild.id)
            Tier, _ = await MemberTier(dueno, S)
            await Log(self.client, i.guild, f"🔁 {rol.mention} pasó de <@{Old['user_id']}> a {dueno.mention}")
            return (f"✅ {rol.mention} ahora es de {dueno.mention}. <@{Old['user_id']}> lo conserva como uno más (puedes quitárselo con el nuevo dueño)."
                    + ("" if Tier else "\n⚠️ El nuevo dueño no tiene tier: en la próxima revisión el rol se borraría."))

        await interaction.response.send_modal(Credential(Do, f"Transferir **@{rol.name}** a **{dueno.display_name}**."))


async def setup(client: commands.Bot) -> None:
    await client.add_cog(Vip(client))
