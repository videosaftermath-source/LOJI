"""/config → Comunidad → Tienda VIP: tier roles, where things go, the shop message and its texts."""

import discord
from discord import ui

from cogs.Modules.Community.panel import Back, Field, Owned, Show, Where
from cogs.Modules.Community.vip import Publish, Settings, ShopView, TextLength
from core.community import Store, ValidColor
from core.vip import ORDER, TIERS

LOJI_RED = discord.Color.from_rgb(150, 12, 18)


async def SettingsEmbed(guild: discord.Guild) -> discord.Embed:
    from cogs.Modules.Community.vip import Db
    from core.vip import MEMBERS

    S = await Settings(guild.id)
    embed = discord.Embed(title="💸 Tienda VIP", color=LOJI_RED)
    embed.description = (
        "**Ko-fi** da y quita los roles de tier; LOJI hace cumplir los beneficios: rol personalizado, canal de voz, "
        "economía, mascotas, Histórico y menciones. Al perder el tier hay **3 días de margen**.\n"
        "-# Los miembros usan `/vip`. Con tu credencial: `/vip regalar`, `/vip asociar`, `/vip transferir`."
    )
    Me = guild.me
    Lines, Warnings = [], []
    for T in ORDER:
        Role = guild.get_role(S.get(f"role_{T}") or 0)
        Count = len(Role.members) if Role else 0
        Lines.append(f"{TIERS[T]['name']}: {Role.mention if Role else '*sin rol*'}" + (f" · {Count} miembro{'s' if Count != 1 else ''}" if Role else ""))
    embed.add_field(name="🏷️ Roles de tier", value="\n".join(Lines), inline=False)
    Anchor = guild.get_role(S.get("anchor") or 0)
    if Anchor and Anchor >= Me.top_role:
        Warnings.append(f"El ancla {Anchor.mention} está por encima del rol de LOJI: los roles personalizados quedarán bajo LOJI.")
    if not Anchor:
        Warnings.append("Sin rol ancla: los roles personalizados se crean abajo del todo de la lista.")
    if "ROLE_ICONS" not in guild.features:
        Warnings.append("El servidor no tiene íconos de rol: los roles personalizados no podrán llevar ícono.")
    embed.add_field(
        name="⚙️ Ajustes",
        value=(f"Roles personalizados debajo de: {Where(guild, S.get('anchor'), 'role')}\n"
               f"Rol Histórico: {Where(guild, S.get('historic_role'), 'role')}\n"
               f"Categoría de voz: {Where(guild, S.get('category'))} · temporales: {S.get('temp_minutes') or 5} min vacíos\n"
               f"Ko-fi: {S['kofi'] or '*sin enlace*'}"),
        inline=False,
    )
    Docs = await Db()[MEMBERS].count_documents({"guild_id": guild.id, "role": {"$ne": None}})
    Gifts = await Db()[MEMBERS].count_documents({"guild_id": guild.id, "gift.until": {"$ne": None}})
    embed.add_field(name="📊", value=f"{Docs} rol{'es' if Docs != 1 else ''} personalizado{'s' if Docs != 1 else ''} · {Gifts} regalo{'s' if Gifts != 1 else ''} activo{'s' if Gifts != 1 else ''}", inline=True)
    embed.add_field(
        name="🛍️ Mensaje de la tienda",
        value=(Where(guild, S["channel"]) + (" · ✅ publicado" if S.get("message_id") else "")) + f"\n-# Texto: {TextLength(guild, S)}/4000",
        inline=True,
    )
    if Warnings:
        embed.add_field(name="⚠️ Revisa", value="\n".join(Warnings)[:1024], inline=False)
    return embed


class VipPanel(Owned):
    def __init__(self, author):
        super().__init__(author)
        for Row, T in enumerate(ORDER):
            Pick = ui.RoleSelect(placeholder=f"🏷️ Rol del tier {TIERS[T]['name']} (el que pone Ko-fi)", min_values=0, max_values=1, row=Row)
            Pick.callback = self.Saver(f"role_{T}")
            self.add_item(Pick)
        self.add_item(Back(row=4))

    @classmethod
    async def Open(cls, interaction, author, note=None):
        await Show(interaction, await SettingsEmbed(interaction.guild), cls(author), note)

    def Saver(self, key):
        async def Save_(interaction: discord.Interaction):
            Values = interaction.data.get("values") or []
            Role = interaction.guild.get_role(int(Values[0])) if Values else None
            if Role and (Role.is_default() or Role.is_bot_managed()):
                return await interaction.response.send_message("❌ Ese rol no sirve.", ephemeral=True)
            await Store().Set(interaction.guild.id, "vip", {key: Role.id if Role else None})
            await Settings(interaction.guild.id)  # refresh the economy's view of the tier roles
            await VipPanel.Open(interaction, self.author, "✅ Guardado.")
        return Save_

    @ui.button(label="Más ajustes", emoji="⚙️", style=discord.ButtonStyle.blurple, row=3)
    async def More(self, interaction: discord.Interaction, _):
        await VipMore.Open(interaction, self.author)

    @ui.button(label="Textos y banners", emoji="✏️", style=discord.ButtonStyle.blurple, row=3)
    async def Texts(self, interaction: discord.Interaction, _):
        await VipTexts.Open(interaction, self.author)

    @ui.button(label="Vista previa", emoji="👁️", style=discord.ButtonStyle.grey, row=3)
    async def Preview(self, interaction: discord.Interaction, _):
        S = await Settings(interaction.guild.id)
        Length = TextLength(interaction.guild, S)
        if Length > 4000:
            return await interaction.response.send_message(f"❌ Los textos suman {Length} caracteres (máximo 4000). Acorta alguno.", ephemeral=True)
        await interaction.response.send_message(view=ShopView(interaction.guild, S), ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    @ui.button(label="Publicar / actualizar", emoji="📤", style=discord.ButtonStyle.green, row=3)
    async def Publish_(self, interaction: discord.Interaction, _):
        await interaction.response.defer()
        await VipPanel.Open(interaction, self.author, await Publish(interaction.guild))


class VipMore(Owned):
    def __init__(self, author):
        super().__init__(author)
        Anchor = ui.RoleSelect(placeholder="📌 Los roles personalizados van justo debajo de…", min_values=0, max_values=1, row=0)
        Anchor.callback = self.Saver("anchor", "role")
        Historic = ui.RoleSelect(placeholder="📜 Rol Histórico (lo reparten los Leyenda)", min_values=0, max_values=1, row=1)
        Historic.callback = self.Saver("historic_role", "role")
        Category = ui.ChannelSelect(placeholder="🔊 Categoría de los canales de voz VIP", channel_types=[discord.ChannelType.category], min_values=0, max_values=1, row=2)
        Category.callback = self.Saver("category", "channel")
        Channel = ui.ChannelSelect(placeholder="🛍️ Canal del mensaje de la tienda", channel_types=[discord.ChannelType.text, discord.ChannelType.news], min_values=0, max_values=1, row=3)
        Channel.callback = self.Saver("channel", "channel")
        for Item in (Anchor, Historic, Category, Channel):
            self.add_item(Item)

    @classmethod
    async def Open(cls, interaction, author, note=None):
        await Show(interaction, await SettingsEmbed(interaction.guild), cls(author), note)

    def Saver(self, key, kind):
        async def Save_(interaction: discord.Interaction):
            Values = interaction.data.get("values") or []
            Value = int(Values[0]) if Values else None
            if kind == "role" and Value:
                Role = interaction.guild.get_role(Value)
                if not Role or Role.is_default() or Role.managed:
                    return await interaction.response.send_message("❌ Ese rol no sirve.", ephemeral=True)
            await Store().Set(interaction.guild.id, "vip", {key: Value})
            await VipMore.Open(interaction, self.author, "✅ Guardado.")
        return Save_

    @ui.button(label="Minutos de los canales temporales", emoji="⏱️", style=discord.ButtonStyle.grey, row=4)
    async def Minutes(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(MinutesModal(self.author, (await Settings(interaction.guild.id)).get("temp_minutes") or 5))

    @ui.button(label="Volver", emoji="⬅️", style=discord.ButtonStyle.grey, row=4)
    async def Back_(self, interaction: discord.Interaction, _):
        await VipPanel.Open(interaction, self.author)


class MinutesModal(ui.Modal, title="Canales de voz temporales"):
    def __init__(self, author, current: int):
        super().__init__()
        self.author = author
        self.value = Field("Minutos vacío antes de borrarse (1-120)", str(current), 3, long=False, required=True)
        self.add_item(self.value)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            Value = int(self.value.value)
            assert 1 <= Value <= 120
        except (ValueError, AssertionError):
            return await interaction.response.send_message("❌ Un número de 1 a 120.", ephemeral=True)
        await Store().Set(interaction.guild.id, "vip", {"temp_minutes": Value})
        await VipMore.Open(interaction, self.author, "✅ Guardado.")


class VipTexts(Owned):
    """Which part of the shop to edit: the header (with the Ko-fi link) or one tier."""

    def __init__(self, author):
        super().__init__(author)
        Pick = ui.Select(placeholder="✏️ ¿Qué parte de la tienda editas?", options=[
            discord.SelectOption(label="Cabecera y pie", value="head", emoji="🛍️", description="Título, texto, pie, banner, enlace de Ko-fi y color"),
            *[discord.SelectOption(label=TIERS[T]["name"], value=T, emoji="✦", description="Precio, texto de beneficios, banner y color") for T in ORDER],
        ], row=0)
        Pick.callback = self.Edit
        self.add_item(Pick)

    @classmethod
    async def Open(cls, interaction, author, note=None):
        embed = await SettingsEmbed(interaction.guild)
        embed.add_field(
            name="✏️ Textos",
            value="Los `:nombre:` de emojis del servidor (por ejemplo `:ESS_sello:`) se convierten solos en el emoji.\n"
                  "Banners recomendados: **1600×600** la cabecera y **1600×400** cada tier (PNG o JPG, enlace directo).",
            inline=False,
        )
        await Show(interaction, embed, cls(author), note)

    async def Edit(self, interaction: discord.Interaction):
        Part = interaction.data["values"][0]
        S = await Settings(interaction.guild.id)
        await interaction.response.send_modal(HeadModal(self.author, S) if Part == "head" else TierModal(self.author, S, Part))

    @ui.button(label="Volver", emoji="⬅️", style=discord.ButtonStyle.grey, row=1)
    async def Back_(self, interaction: discord.Interaction, _):
        await VipPanel.Open(interaction, self.author)


def CheckLink(value: str) -> bool:
    return not value or value.startswith(("http://", "https://"))


class HeadModal(ui.Modal, title="Tienda: cabecera y pie"):
    def __init__(self, author, s: dict):
        super().__init__()
        self.author = author
        self.fields = {
            "title": Field("Título", s["title"], 200, long=False, required=True),
            "text": Field("Texto", s["text"], 1000),
            "footer": Field("Pie", s["footer"], 600),
            "kofi": Field("Enlace de Ko-fi", s["kofi"], 300, long=False),
            "banner": Field("Banner (enlace, vacío = sin banner)", s["banner"], 400, long=False),
        }
        for F in self.fields.values():
            self.add_item(F)

    async def on_submit(self, interaction: discord.Interaction):
        Values = {K: F.value.strip() for K, F in self.fields.items()}
        if not CheckLink(Values["kofi"]) or not CheckLink(Values["banner"]):
            return await interaction.response.send_message("❌ Los enlaces tienen que empezar por `https://`.", ephemeral=True)
        await Store().Set(interaction.guild.id, "vip", Values)
        await VipTexts.Open(interaction, self.author, "✅ Guardado. Pulsa **Publicar / actualizar** para aplicarlo.")


class TierModal(ui.Modal):
    def __init__(self, author, s: dict, tier: str):
        super().__init__(title=f"Tienda: {TIERS[tier]['name']}")
        self.author, self.tier = author, tier
        self.price = Field("Precio", s.get(f"price_{tier}") or TIERS[tier]["price"], 60, long=False, required=True)
        self.text = Field("Beneficios", s.get(f"text_{tier}") or "", 2000, required=True)
        self.banner = Field("Banner (enlace, vacío = sin banner)", s.get(f"banner_{tier}") or "", 400, long=False)
        self.color = Field("Color de la línea (hex)", s.get(f"color_{tier}") or s["color"], 7, long=False, required=True)
        for F in (self.price, self.text, self.banner, self.color):
            self.add_item(F)

    async def on_submit(self, interaction: discord.Interaction):
        Banner, Color_ = self.banner.value.strip(), self.color.value.strip()
        if not CheckLink(Banner):
            return await interaction.response.send_message("❌ El banner tiene que ser un enlace `https://`.", ephemeral=True)
        if not ValidColor(Color_):
            return await interaction.response.send_message("❌ El color va en hex, por ejemplo `#E3C567`.", ephemeral=True)
        T = self.tier
        await Store().Set(interaction.guild.id, "vip", {
            f"price_{T}": self.price.value.strip(), f"text_{T}": self.text.value.strip(), f"banner_{T}": Banner,
            f"color_{T}": Color_ if Color_.startswith("#") else f"#{Color_}",
        })
        await VipTexts.Open(interaction, self.author, "✅ Guardado. Pulsa **Publicar / actualizar** para aplicarlo.")
