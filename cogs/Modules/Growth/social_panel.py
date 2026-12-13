"""/config → 🎉 Crecimiento y Entretenimiento → ⭐ Karma and 🏆 Top semanal."""

import discord
from discord import ui

from cogs.Modules.Community.panel import Field, Owned, Show
from core import karma as K
from core import rank_card as R
from core import weekly as W
from core.community import Store

LOJI_RED = discord.Color.from_rgb(150, 12, 18)


def Coins(n) -> str:
    return f"{int(n):,}".replace(",", ".")


# ======================= karma =======================


async def KarmaEmbed(guild: discord.Guild) -> discord.Embed:
    Config = await Store().Get(guild.id)
    S = Config["karma"]
    Needed = guild.get_role(K.RequiredRole(S, Config["levels"]) or 0)
    embed = discord.Embed(title="⭐ Karma", color=LOJI_RED)
    embed.description = ("Para presumir: sale en `/perfil`. Se puede dar y quitar (nunca baja de 0).\n"
                         "-# `/karma dar · quitar · ver` · `/top karma`")
    embed.add_field(name="Quién puede dar", value=(Needed.mention + ("" if S.get("role") else " (el primer rango)")) if Needed else "Todo el mundo", inline=False)
    embed.add_field(name="Al día", value=f"**{S['daily']}** · boosters **{S['daily_booster']}** · tiers VIP **{S['daily_vip']}**\n"
                                         f"Quitar: **{S.get('take_daily', 3)}** · tiers VIP **{S.get('take_daily_vip', 5)}**\n"
                                         f"Como mucho **{S['per_target']}** al día a la misma persona (dar y quitar por separado)", inline=False)
    return embed


class KarmaPanel(Owned):
    def __init__(self, author):
        super().__init__(author)
        Pick = ui.RoleSelect(placeholder="Rol para dar karma (vacío = el primer rango, Visitante)", min_values=0, max_values=1, row=0)
        Pick.callback = self.Role
        self.add_item(Pick)

    @classmethod
    async def Open(cls, interaction, author, note=None):
        await Show(interaction, await KarmaEmbed(interaction.guild), cls(author), note)

    async def Role(self, interaction: discord.Interaction):
        Values = interaction.data.get("values") or []
        await Store().Set(interaction.guild.id, "karma", {"role": int(Values[0]) if Values else None})
        await KarmaPanel.Open(interaction, self.author, "✅ Guardado.")

    @ui.button(label="Límites", emoji="🔢", style=discord.ButtonStyle.blurple, row=1)
    async def Limits(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(KarmaLimits(self.author, (await Store().Get(interaction.guild.id))["karma"]))

    @ui.button(label="Límites para quitar", emoji="➖", style=discord.ButtonStyle.blurple, row=1)
    async def TakeLimits(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(KarmaTakeLimits(self.author, (await Store().Get(interaction.guild.id))["karma"]))

    @ui.button(label="Volver", emoji="⬅️", style=discord.ButtonStyle.grey, row=1)
    async def Back(self, interaction: discord.Interaction, _):
        from cogs.Modules.Growth.panel import GrowthPanel

        await GrowthPanel.Open(interaction, self.author)


class KarmaTakeLimits(ui.Modal, title="Límites para quitar karma"):
    def __init__(self, author, s: dict):
        super().__init__()
        self.author = author
        self.daily = Field("Quitar al día (todos)", str(s.get("take_daily", 3)), 3, long=False, required=True)
        self.vip = Field("Quitar al día (tiers VIP)", str(s.get("take_daily_vip", 5)), 3, long=False, required=True)
        self.add_item(self.daily)
        self.add_item(self.vip)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            Values = [int(F.value) for F in (self.daily, self.vip)]
            assert all(1 <= V <= 100 for V in Values)
        except (ValueError, AssertionError):
            return await interaction.response.send_message("❌ Números del 1 al 100.", ephemeral=True)
        await Store().Set(interaction.guild.id, "karma", dict(zip(("take_daily", "take_daily_vip"), Values)))
        await KarmaPanel.Open(interaction, self.author, "✅ Guardado.")


class KarmaLimits(ui.Modal, title="Límites de karma"):
    def __init__(self, author, s: dict):
        super().__init__()
        self.author = author
        self.daily = Field("Karma al día (todos)", str(s["daily"]), 3, long=False, required=True)
        self.booster = Field("Karma al día (boosters)", str(s["daily_booster"]), 3, long=False, required=True)
        self.vip = Field("Karma al día (tiers VIP)", str(s["daily_vip"]), 3, long=False, required=True)
        self.target = Field("Al día a la misma persona", str(s["per_target"]), 2, long=False, required=True)
        for F in (self.daily, self.booster, self.vip, self.target):
            self.add_item(F)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            Values = [int(F.value) for F in (self.daily, self.booster, self.vip, self.target)]
            assert all(1 <= V <= 100 for V in Values)
        except (ValueError, AssertionError):
            return await interaction.response.send_message("❌ Números del 1 al 100.", ephemeral=True)
        await Store().Set(interaction.guild.id, "karma", dict(zip(("daily", "daily_booster", "daily_vip", "per_target"), Values)))
        await KarmaPanel.Open(interaction, self.author, "✅ Guardado.")


# ======================= weekly top =======================


async def WeeklyEmbed(guild: discord.Guild) -> discord.Embed:
    Config = await Store().Get(guild.id)
    S = Config["weekly"]
    embed = discord.Embed(title="🏆 Top semanal", color=LOJI_RED)
    Next = W.Aware(S.get("next_close"))
    embed.description = (("🟢 **Activo**" if S["enabled"] else "⏸️ **Pausado**")
                         + f" · cierra cada **{W.DAYS[int(S['close_day'])]}** a las **{S['close_time']}** (hora del servidor)"
                         + (f" · el próximo {discord.utils.format_dt(Next, 'R')}" if Next and S["enabled"] else "")
                         + "\nCuenta los puntos ganados **chateando** esa semana. Al cerrar: premios, podio en imagen y semana nueva."
                         + "\n-# `/top semanal` para ver cómo va")
    Channel = guild.get_channel(S.get("channel") or 0)
    Shared = guild.get_role(S.get("role") or 0)
    embed.add_field(name="Dónde y rol", value=f"Podio en {Channel.mention if Channel else '*sin canal*'}\nRol para los ganadores: {Shared.mention if Shared else '*ninguno*'}", inline=False)
    Lines = []
    for Place in range(1, int(S["positions"]) + 1):
        P = W.Prize(S, Place)
        Roles = " ".join(R_.mention for R_ in (guild.get_role(I) for I in P["roles"]) if R_)
        Parts = [X for X in (Roles, f"{Coins(P['coins'])} monedas" if int(P.get("coins") or 0) else "",
                             f"x{float(P['x']):g} en monedas la semana siguiente" if float(P.get("x") or 1) > 1 else "") if X]
        Lines.append(f"`#{Place}` " + (" · ".join(Parts) or "*solo el rol de ganadores*"))
    embed.add_field(name=f"Premios (top {S['positions']})", value="\n".join(Lines)[:1024], inline=False)
    Ids = [I for I, _ in R.BANNER_LIST]
    Number = f"{Ids.index(S['banner']) + 1:02d}" if S.get("banner") in R.NAMES else "?"
    embed.add_field(name="Fondo del podio", value=f"`{Number}` {R.NAMES.get(S.get('banner'), '?')}", inline=True)
    if S.get("winners"):
        embed.add_field(name="Ganadores actuales", value=" ".join(f"<@{U}>" for U in S["winners"])[:1024], inline=True)
    return embed


class WeeklyPanel(Owned):
    def __init__(self, author):
        super().__init__(author)
        Channel = ui.ChannelSelect(placeholder="Canal donde sale el podio", channel_types=[discord.ChannelType.text, discord.ChannelType.news], min_values=0, max_values=1, row=0)
        Channel.callback = self.Saver("channel")
        Role = ui.RoleSelect(placeholder="Rol para todos los ganadores (Top semanal)", min_values=0, max_values=1, row=1)
        Role.callback = self.Saver("role")
        self.add_item(Channel)
        self.add_item(Role)
        Place = ui.Select(placeholder="🎁 Editar el premio de un puesto…", row=2,
                          options=[discord.SelectOption(label=f"Puesto {I}", value=str(I)) for I in range(1, W.MAX_POSITIONS + 1)])
        Place.callback = self.EditPrize
        self.add_item(Place)

    @classmethod
    async def Open(cls, interaction, author, note=None):
        await Show(interaction, await WeeklyEmbed(interaction.guild), cls(author), note)

    async def EditPrize(self, interaction: discord.Interaction):
        Place = int(interaction.data["values"][0])
        await interaction.response.send_modal(PrizeModal(self.author, (await Store().Get(interaction.guild.id))["weekly"], Place))

    def Saver(self, key):
        async def Save(interaction: discord.Interaction):
            Values = interaction.data.get("values") or []
            Value = int(Values[0]) if Values else None
            if key == "role" and Value:
                Role = interaction.guild.get_role(Value)
                if not Role or Role.managed or Role >= interaction.guild.me.top_role:
                    return await interaction.response.send_message("❌ No puedo dar ese rol (es automático o está por encima del mío).", ephemeral=True)
            await Store().Set(interaction.guild.id, "weekly", {key: Value})
            await WeeklyPanel.Open(interaction, self.author, "✅ Guardado.")
        return Save

    @ui.button(label="Cierre, puestos y fondo", emoji="🗓️", style=discord.ButtonStyle.blurple, row=3)
    async def Schedule(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(ScheduleModal(self.author, (await Store().Get(interaction.guild.id))["weekly"]))

    @ui.button(label="Imagen propia", emoji="🖼️", style=discord.ButtonStyle.blurple, row=3)
    async def CustomImage(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(PodiumImageModal(self.author))

    @ui.button(label="Activar / pausar", emoji="⏯️", style=discord.ButtonStyle.green, row=3)
    async def Toggle(self, interaction: discord.Interaction, _):
        Config = await Store().Get(interaction.guild.id)
        S = Config["weekly"]
        if not S["enabled"] and not S.get("channel"):
            return await WeeklyPanel.Open(interaction, self.author, "❌ Elige primero el canal del podio.")
        Changes = {"enabled": not S["enabled"]}
        if not S["enabled"]:
            Changes["next_close"] = W.NextClose(W.Now(), S, Config["levels"].get("utc_offset") or 0)
        await Store().Set(interaction.guild.id, "weekly", Changes)
        await WeeklyPanel.Open(interaction, self.author, "🟢 Top semanal activado: la semana empieza a contar." if not S["enabled"] else "⏸️ Pausado.")

    @ui.button(label="Vista previa", emoji="👁️", style=discord.ButtonStyle.grey, row=3)
    async def Preview(self, interaction: discord.Interaction, _):
        from cogs.Modules.Growth.weekly import PodiumFile, Standings

        await interaction.response.defer(ephemeral=True, thinking=True)
        Config = await Store().Get(interaction.guild.id)
        S, Offset = Config["weekly"], Config["levels"].get("utc_offset") or 0
        Week = W.CurrentWeek(W.Now(), S, Offset)
        Top = await Standings(interaction.guild, Week, 3)
        if not Top:
            Top = [(interaction.user, 12345)]
        Close = W.Aware(S.get("next_close")) or W.NextClose(W.Now(), S, Offset)
        await interaction.followup.send("Así va el podio de esta semana (vista previa):", file=await PodiumFile(interaction.guild, Top, S, Close, Offset), ephemeral=True)

    @ui.button(label="Cerrar la semana ya", emoji="🏁", style=discord.ButtonStyle.red, row=4)
    async def CloseNow(self, interaction: discord.Interaction, _):
        from cogs.Modules.Community.vip import Credential

        Cog = interaction.client.get_cog("WeeklyTop")
        Guild = interaction.guild

        async def Do(i: discord.Interaction) -> str:
            if not Cog:
                return "❌ El módulo no está cargado."
            return await Cog.Close(Guild, by=i.user.id)
        await interaction.response.send_modal(Credential(Do, "Cerrar la semana **ahora**: se dan los premios y se publica el podio. La siguiente semana cierra en su día normal."))

    @ui.button(label="Volver", emoji="⬅️", style=discord.ButtonStyle.grey, row=4)
    async def Back(self, interaction: discord.Interaction, _):
        from cogs.Modules.Growth.panel import GrowthPanel

        await GrowthPanel.Open(interaction, self.author)


class PrizeModal(ui.Modal):
    def __init__(self, author, s: dict, place: int):
        super().__init__(title=f"Premio del puesto {place}")
        self.author, self.place = author, place
        Current = W.Prize(s, place)
        Defaults = [discord.SelectDefaultValue(id=I, type=discord.SelectDefaultValueType.role) for I in Current["roles"]]
        self.role = ui.RoleSelect(min_values=0, max_values=W.MAX_PRIZE_ROLES, required=False, default_values=Defaults)
        self.add_item(ui.Label(text="Roles para este puesto (hasta 3, vacío = ninguno)", component=self.role))
        self.coins = ui.TextInput(label="Monedas", default=str(int(Current.get("coins") or 0)), max_length=9)
        self.x = ui.TextInput(label="x de monedas la semana siguiente (1 = nada)", default=f"{float(Current.get('x') or 1):g}", max_length=4)
        self.add_item(self.coins)
        self.add_item(self.x)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            Coins_ = int(self.coins.value.replace(".", "").strip() or 0)
            X = round(float(self.x.value.replace(",", ".").lstrip("xX") or 1), 2)
            assert Coins_ >= 0 and 1 <= X <= 5
        except (ValueError, AssertionError):
            return await interaction.response.send_message("❌ Monedas: un número; multiplicador: de 1 a 5.", ephemeral=True)
        Roles = list(self.role.values)[:W.MAX_PRIZE_ROLES]
        Bad = [R_ for R_ in Roles if R_.managed or R_ >= interaction.guild.me.top_role]
        if Bad:
            return await interaction.response.send_message(f"❌ No puedo dar {', '.join(R_.mention for R_ in Bad)} (está por encima de mi rol o es de una integración).",
                                                           ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
        S = (await Store().Get(interaction.guild.id))["weekly"]
        Prizes = list(S.get("prizes") or [])
        while len(Prizes) < self.place:
            Prizes.append({"roles": [], "coins": 0, "x": 1.0})
        Prizes[self.place - 1] = {"roles": [R_.id for R_ in Roles], "coins": Coins_, "x": X}
        Changes = {"prizes": Prizes}
        if self.place > int(S["positions"]):
            Changes["positions"] = self.place  # editing a later position means it gets a prize too
        await Store().Set(interaction.guild.id, "weekly", Changes)
        await WeeklyPanel.Open(interaction, self.author, f"✅ Premio del puesto {self.place} guardado.")


class PodiumImageModal(ui.Modal, title="Imagen propia del podio"):
    def __init__(self, author):
        super().__init__()
        self.author = author
        self.add_item(ui.TextDisplay("Sube una imagen para el fondo del podio (se recorta a 1500×780 desde el centro). "
                                     "Envía el formulario **sin imagen** para volver a usar uno de los 12 fondos."))
        self.file = ui.FileUpload(min_values=0, max_values=1, required=False)
        self.add_item(ui.Label(text="Imagen (PNG, JPG o WEBP)", component=self.file))

    async def on_submit(self, interaction: discord.Interaction):
        import asyncio

        from cogs.Modules.Growth.weekly import ASSETS, Db

        File = (self.file.values or [None])[0]
        if not File:
            await Db()[ASSETS].delete_one({"_id": interaction.guild.id})
            return await WeeklyPanel.Open(interaction, self.author, "✅ Imagen propia quitada: el podio usa uno de los 12 fondos.")
        if File.size > 8 * 1024 * 1024:
            return await interaction.response.send_message("❌ Máximo 8 MB.", ephemeral=True)
        try:
            Data = await asyncio.to_thread(R.PrepareUpload, await File.read(), (1500, 780))
        except ValueError as e:
            return await interaction.response.send_message(f"❌ {e}", ephemeral=True)
        await Db()[ASSETS].update_one({"_id": interaction.guild.id}, {"$set": {"image": Data}}, upsert=True)
        await WeeklyPanel.Open(interaction, self.author, "✅ Imagen propia guardada. Mírala con **👁️ Vista previa**.")


class ScheduleModal(ui.Modal, title="Cierre, puestos y fondo"):
    def __init__(self, author, s: dict):
        super().__init__()
        self.author = author
        self.day = Field("Día del cierre (lunes … domingo)", W.DAYS[int(s["close_day"])], 10, long=False, required=True)
        self.time = Field("Hora del cierre (23:59)", s["close_time"], 5, long=False, required=True)
        self.positions = Field(f"Puestos con premio (1-{W.MAX_POSITIONS})", str(s["positions"]), 2, long=False, required=True)
        Current = [I for I, _ in R.BANNER_LIST].index(s["banner"]) + 1 if s.get("banner") in R.NAMES else 7
        self.banner = Field("Fondo del podio (1-12, como en /tarjeta fondo)", str(Current), 2, long=False, required=True)
        self.name = Field("Nombre del servidor en las imágenes", "", 40, long=False)
        for F in (self.day, self.time, self.positions, self.banner, self.name):
            self.add_item(F)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            Day = W.ParseDay(self.day.value)
            Hour, Minute = W.ParseTime(self.time.value)
            Positions, Banner = int(self.positions.value), int(self.banner.value)
            assert 1 <= Positions <= W.MAX_POSITIONS and 1 <= Banner <= len(R.BANNER_LIST)
        except (ValueError, AssertionError):
            return await interaction.response.send_message(f"❌ Día (lunes…domingo), hora como 23:59, puestos de 1 a {W.MAX_POSITIONS} y fondo de 1 a 12.", ephemeral=True)
        from cogs.Modules.Growth.weekly import Db

        Config = await Store().Get(interaction.guild.id)
        Changes = {"close_day": Day, "close_time": f"{Hour:02d}:{Minute:02d}", "positions": Positions, "banner": R.BANNER_LIST[Banner - 1][0]}
        Old = W.Aware(Config["weekly"].get("next_close"))
        if Config["weekly"]["enabled"]:  # the running week now ends at the new time, and keeps its points
            Changes["next_close"] = W.NextClose(W.Now(), {**Config["weekly"], **Changes}, Config["levels"].get("utc_offset") or 0)
            if Old and W.WeekId(Old) != W.WeekId(Changes["next_close"]):
                await Db()[W.WEEK].update_many({"guild_id": interaction.guild.id, "week": W.WeekId(Old)}, {"$set": {"week": W.WeekId(Changes["next_close"])}})
        await Store().Set(interaction.guild.id, "weekly", Changes)
        if self.name.value.strip():
            await Store().Set(interaction.guild.id, "levels", {"display_name": self.name.value.strip()})
        await WeeklyPanel.Open(interaction, self.author, "✅ Guardado.")
