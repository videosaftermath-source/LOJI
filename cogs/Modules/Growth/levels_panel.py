"""/config → 🎉 Crecimiento y Entretenimiento → 📈 Niveles (and the "new era" launch steps)."""

from datetime import timezone

import discord
from discord import ui

from cogs.Modules.Community.panel import Field, Owned, Show
from cogs.Modules.Growth.levels import Db, Settings
from core import levels as L
from core.community import Store

LOJI_RED = discord.Color.from_rgb(150, 12, 18)


def Mask(key: str | None) -> str:
    return f"`{key[:4]}…{key[-4:]}`" if key and len(key) > 10 else ("`configurada`" if key else "*sin clave*")


async def LevelsEmbed(guild: discord.Guild, cog) -> discord.Embed:
    S = await Settings(guild.id)
    embed = discord.Embed(title="📈 Niveles · la nueva era", color=LOJI_RED)
    embed.description = (
        ("🟢 **Dando XP**" if S["enabled"] else "⏸️ **Sin dar XP todavía**")
        + f" · {S['min_xp']}–{S['max_xp']} XP por mensaje, como mucho cada {S['cooldown'] // 60 if S['cooldown'] % 60 == 0 else S['cooldown']} "
        + ("min" if S["cooldown"] % 60 == 0 else "s") + f" · nivel n = {S['curve']}·n² XP\n"
        + "-# `/niveles ver · top · era-tatsu` para todos · `/niveles xp` para administración"
    )
    Channels = " ".join(f"<#{C}>" for C in S["channels"]) or "*ninguno: elige abajo*"
    embed.add_field(name="💬 Canales que dan XP", value=Channels[:1024], inline=False)
    Rewards = "\n".join(f"{L.Coins(R['xp'])} XP → <@&{R['role']}>" for R in L.Rewards(S)) or "*ninguno*"
    embed.add_field(name="🏅 Roles por XP " + ("(se acumulan)" if S["stack"] else "(solo el más alto)"), value=Rewards[:1024], inline=False)
    Mult = "\n".join(f"<@&{M['role']}> x{M['x']:g}" for M in S["multipliers"]) or "*ninguno*"
    embed.add_field(name="✖️ Multiplicadores (cuenta el mayor)", value=f"{Mult}\nCon tag o vanity: x{S['supporter_bonus']:g} extra"[:1024], inline=True)
    embed.add_field(name="⬆️ Al subir", value=f"Reacción {S['reaction'] or '—'} · mensaje solo al ganar rol", inline=True)
    Time, Why = L.TimeBonus(S, L.Now())
    Until = L.Aware(S.get("event_until"))
    Event = (f"⚡ **Evento x{S['event_x']:g}** hasta {discord.utils.format_dt(Until, 'f')}" if Until and Until > L.Now() and S["event_x"] > 1 else "Sin evento de XP")
    embed.add_field(
        name="📅 Fines de semana y eventos",
        value=(f"Sábado y domingo x{S['weekend_x']:g}" if S["weekend_x"] > 1 else "Fines de semana sin extra") + f" (UTC{S['utc_offset']:+g})\n{Event}"
        + (f"\n**Ahora mismo: x{Time:g} por {Why}**" if Why else ""),
        inline=False,
    )
    Imported = S.get("imported") or {}
    At = Imported.get("at") or L.Now()
    At = At if At.tzinfo else At.replace(tzinfo=timezone.utc)  # Mongo gives naive UTC dates
    Era = guild.get_role(S.get("era_role") or 0)
    embed.add_field(
        name="🏛️ Era Tatsu",
        value=(f"Ranking importado: **{L.Coins(Imported['count'])}** personas · {discord.utils.format_dt(At, 'R')}" if Imported else "Ranking sin importar")
        + f"\nRol: {Era.mention if Era else '*sin elegir*'} desde {L.Coins(S['era_min'])} pts · clave {Mask(S.get('tatsu_key'))}",
        inline=False,
    )
    Job = cog.Job(guild.id) if cog else None
    if Job:
        State = "❌ " + Job["error"] if Job["error"] else ("✅ terminado" if Job["finished"] else "⏳ en marcha")
        Count = f"{L.Coins(Job['done'])}" + (f"/{L.Coins(Job['total'])}" if Job["total"] else "")
        embed.add_field(name=f"🛠️ {Job['name']}", value=f"{State} · {Count}"[:1024], inline=False)
    return embed


class LevelsPanel(Owned):
    def __init__(self, author):
        super().__init__(author)
        Pick = ui.ChannelSelect(placeholder="💬 Canales que dan XP (elige todos a la vez)", min_values=0, max_values=25,
                                channel_types=[discord.ChannelType.text, discord.ChannelType.news, discord.ChannelType.forum], row=0)
        Pick.callback = self.Channels
        self.add_item(Pick)

    @classmethod
    async def Open(cls, interaction, author, note=None):
        await Show(interaction, await LevelsEmbed(interaction.guild, interaction.client.get_cog("Levels")), cls(author), note)

    async def Channels(self, interaction: discord.Interaction):
        await Store().Set(interaction.guild.id, "levels", {"channels": [int(V) for V in interaction.data.get("values") or []]})
        await LevelsPanel.Open(interaction, self.author, "✅ Canales guardados.")

    @ui.button(label="Rol por XP", emoji="🏅", style=discord.ButtonStyle.blurple, row=1)
    async def Reward(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(RoleValueModal(self.author, "roles", "Rol por XP", "XP necesaria (0 = quitar este rol)", "xp"))

    @ui.button(label="Multiplicador", emoji="✖️", style=discord.ButtonStyle.blurple, row=1)
    async def Multiplier(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(RoleValueModal(self.author, "multipliers", "Multiplicador de XP", "Multiplicador (1 = quitar), p. ej. 1.5", "x"))

    @ui.button(label="Ajustes", emoji="⚙️", style=discord.ButtonStyle.grey, row=1)
    async def Tune(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(TuneModal(self.author, await Settings(interaction.guild.id)))

    @ui.button(label="Acumular / solo el más alto", emoji="🔁", style=discord.ButtonStyle.grey, row=1)
    async def Stack(self, interaction: discord.Interaction, _):
        S = await Settings(interaction.guild.id)
        await Store().Set(interaction.guild.id, "levels", {"stack": not S["stack"]})
        await LevelsPanel.Open(interaction, self.author, "✅ Ahora los roles " + ("se acumulan." if not S["stack"] else "se reemplazan: solo el más alto."))

    @ui.button(label="Fines de semana, eventos y curva", emoji="📅", style=discord.ButtonStyle.grey, row=2)
    async def Pace(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(PaceModal(self.author, await Settings(interaction.guild.id)))

    @ui.button(label="Era Tatsu y clave", emoji="🏛️", style=discord.ButtonStyle.grey, row=2)
    async def Era(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(EraModal(self.author, await Settings(interaction.guild.id)))

    @ui.button(label="Nueva era (lanzamiento)", emoji="🌅", style=discord.ButtonStyle.green, row=2)
    async def Launch(self, interaction: discord.Interaction, _):
        await LaunchPanel.Open(interaction, self.author)

    @ui.button(label="Volver", emoji="⬅️", style=discord.ButtonStyle.grey, row=2)
    async def Back(self, interaction: discord.Interaction, _):
        from cogs.Modules.Growth.panel import GrowthPanel

        await GrowthPanel.Open(interaction, self.author)


class RoleValueModal(ui.Modal):
    """A role + a number: XP for a reward role, or the multiplier for a role."""

    def __init__(self, author, key: str, title: str, label: str, field: str):
        super().__init__(title=title)
        self.author, self.key, self.field = author, key, field
        self.role = ui.RoleSelect(min_values=1, max_values=1)
        self.add_item(ui.Label(text="Rol", component=self.role))
        self.value = ui.TextInput(label=label, max_length=12)
        self.add_item(self.value)

    async def on_submit(self, interaction: discord.Interaction):
        Role = self.role.values[0]
        if Role.is_default() or Role.managed:
            return await interaction.response.send_message("❌ Ese rol no sirve.", ephemeral=True)
        try:
            if self.field == "xp":
                Value = int(self.value.value.replace(".", "").strip())
                assert 0 <= Value <= 1_000_000_000
                Remove = Value == 0
            else:
                Value = round(float(self.value.value.strip().lstrip("xX").replace(",", ".")), 2)
                assert 1 <= Value <= 10
                Remove = Value == 1
        except (ValueError, AssertionError):
            return await interaction.response.send_message("❌ Número no válido (XP: un entero; multiplicador: de 1 a 10).", ephemeral=True)
        if not Remove and Role >= interaction.guild.me.top_role and self.field == "xp":
            return await interaction.response.send_message(f"❌ {Role.mention} está por encima del rol de LOJI: no podría darlo.", ephemeral=True)
        S = await Settings(interaction.guild.id)
        Items = [I for I in S[self.key] if I["role"] != Role.id] + ([] if Remove else [{"role": Role.id, self.field: Value}])
        await Store().Set(interaction.guild.id, "levels", {self.key: Items})
        await LevelsPanel.Open(interaction, self.author, f"✅ {'Quitado' if Remove else 'Guardado'}: {Role.mention}.")


class TuneModal(ui.Modal, title="Ajustes de niveles"):
    def __init__(self, author, s: dict):
        super().__init__()
        self.author = author
        self.low = Field("XP mínima por mensaje", str(s["min_xp"]), 5, long=False, required=True)
        self.high = Field("XP máxima por mensaje", str(s["max_xp"]), 5, long=False, required=True)
        self.cooldown = Field("Segundos entre mensajes que dan XP", str(s["cooldown"]), 5, long=False, required=True)
        self.bonus = Field("Extra con tag o vanity (1.2 = +20 %)", str(s["supporter_bonus"]), 5, long=False, required=True)
        self.reaction = Field("Reacción al subir de nivel (vacío = ninguna)", s["reaction"] or "", 60, long=False)
        for F in (self.low, self.high, self.cooldown, self.bonus, self.reaction):
            self.add_item(F)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            Low, High, Cool = int(self.low.value), int(self.high.value), int(self.cooldown.value)
            Bonus = round(float(self.bonus.value.replace(",", ".")), 2)
            assert 1 <= Low <= High <= 10_000 and 10 <= Cool <= 3600 and 1 <= Bonus <= 5
        except (ValueError, AssertionError):
            return await interaction.response.send_message("❌ Revisa los números: XP de 1 a 10.000 (mínima ≤ máxima), de 10 a 3600 s, extra de 1 a 5.", ephemeral=True)
        await Store().Set(interaction.guild.id, "levels", {"min_xp": Low, "max_xp": High, "cooldown": Cool, "supporter_bonus": Bonus,
                                                           "reaction": self.reaction.value.strip() or None})
        await LevelsPanel.Open(interaction, self.author, "✅ Guardado.")


class PaceModal(ui.Modal, title="Fines de semana, eventos y curva"):
    def __init__(self, author, s: dict):
        super().__init__()
        self.author = author
        self.weekend = Field("Fines de semana: multiplicador (1 = nada)", f"{s['weekend_x']:g}", 5, long=False, required=True)
        self.offset = Field("Hora del servidor: UTC… (p. ej. -5)", f"{s['utc_offset']:g}", 5, long=False, required=True)
        self.event = Field("Evento de XP: multiplicador (1 = terminarlo)", f"{s['event_x']:g}", 5, long=False, required=True)
        self.length = Field("Evento: cuánto dura (48h, 2d…; vacío = igual)", "", 20, long=False)
        self.curve = Field("Separación de niveles (68 = la de Tatsu)", str(s["curve"]), 4, long=False, required=True)
        for F in (self.weekend, self.offset, self.event, self.length, self.curve):
            self.add_item(F)

    async def on_submit(self, interaction: discord.Interaction):
        from core.giveaways import ParseDuration

        try:
            Weekend = round(float(self.weekend.value.replace(",", ".")), 2)
            Offset = float(self.offset.value.replace(",", "."))
            Event = round(float(self.event.value.replace(",", ".")), 2)
            Curve = int(self.curve.value)
            assert 1 <= Weekend <= 5 and -12 <= Offset <= 14 and 1 <= Event <= 10 and 10 <= Curve <= 1000
        except (ValueError, AssertionError):
            return await interaction.response.send_message("❌ Multiplicadores de 1 a 5 (evento hasta 10), UTC de -12 a 14 y separación de 10 a 1000.", ephemeral=True)
        Changes = {"weekend_x": Weekend, "utc_offset": Offset, "event_x": Event, "curve": Curve}
        S = await Settings(interaction.guild.id)
        if Event <= 1:
            Changes["event_until"] = None
        elif self.length.value.strip():
            try:
                Changes["event_until"] = L.Now() + ParseDuration(self.length.value)
            except ValueError as e:
                return await interaction.response.send_message(f"❌ {e}", ephemeral=True)
        elif not (L.Aware(S.get("event_until")) and L.Aware(S["event_until"]) > L.Now()):
            return await interaction.response.send_message("❌ Para empezar un evento, dime cuánto dura (por ejemplo `48h`).", ephemeral=True)
        await Store().Set(interaction.guild.id, "levels", Changes)
        await LevelsPanel.Open(interaction, self.author, "✅ Guardado." + (" ⚡ Evento de XP en marcha." if Event > 1 else ""))


class EraModal(ui.Modal, title="Era Tatsu"):
    def __init__(self, author, s: dict):
        super().__init__()
        self.author = author
        self.role = ui.RoleSelect(min_values=0, max_values=1, required=False)
        self.add_item(ui.Label(text="Rol Era Tatsu (vacío = el que ya estaba)", component=self.role))
        self.min = Field("Puntos de Tatsu para recibirlo", str(s["era_min"]), 10, long=False, required=True)
        self.key = Field("Clave de Tatsu (vacío = igual · «borrar»)", "", 120, long=False)
        self.add_item(self.min)
        self.add_item(self.key)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            Min = int(self.min.value.replace(".", "").strip())
            assert Min >= 0
        except (ValueError, AssertionError):
            return await interaction.response.send_message("❌ Los puntos son un número.", ephemeral=True)
        Changes = {"era_min": Min}
        if self.role.values:
            Role = self.role.values[0]
            if Role >= interaction.guild.me.top_role or Role.managed or Role.is_default():
                return await interaction.response.send_message("❌ No puedo dar ese rol (es automático o está por encima del mío).", ephemeral=True)
            Changes["era_role"] = Role.id
        Key = self.key.value.strip()
        if Key.lower() == "borrar":
            Changes["tatsu_key"] = None
        elif Key:
            Changes["tatsu_key"] = Key
        await Store().Set(interaction.guild.id, "levels", Changes)
        await LevelsPanel.Open(interaction, self.author, "✅ Guardado.")


class LaunchPanel(Owned):
    """The launch, step by step (each one can be repeated safely)."""

    @classmethod
    async def Open(cls, interaction, author, note=None):
        embed = await LevelsEmbed(interaction.guild, interaction.client.get_cog("Levels"))
        embed.add_field(
            name="🌅 Pasos de la nueva era",
            value=(
                "**0.** En el panel de Tatsu, **apaga sus niveles y sus roles por nivel** (si no, los vuelve a poner).\n"
                "**1. 📥 Importar Tatsu:** guarda la foto del ranking (salón de la fama y rol Era Tatsu). No da XP.\n"
                "**2. 🧹 Quitar roles de nivel:** se los quita a todos (credencial del Tenno). Los recuperan con XP.\n"
                "**3. 🏛️ Dar Era Tatsu:** a quien tenga los puntos mínimos y siga en el servidor.\n"
                "**4. ▶️ Activar XP:** LOJI empieza a contar.\n"
                "-# Los pasos 2 y 3 van despacio a propósito (para no saturar a Discord): pueden tardar un rato."
            ),
            inline=False,
        )
        await Show(interaction, embed, cls(author), note)

    def Cog(self, interaction):
        return interaction.client.get_cog("Levels")

    @ui.button(label="1 · Importar Tatsu", emoji="📥", style=discord.ButtonStyle.blurple, row=0)
    async def Import(self, interaction: discord.Interaction, _):
        Cog = self.Cog(interaction)
        S = await Settings(interaction.guild.id)
        if not S.get("tatsu_key"):
            return await LaunchPanel.Open(interaction, self.author, "❌ Pon primero la clave de Tatsu en **Era Tatsu y clave**.")
        By = interaction.user.id
        Note = Cog.Start(interaction.guild, "Importar ranking de Tatsu", lambda Job: Cog.ImportTatsu(interaction.guild, By, Job))
        await LaunchPanel.Open(interaction, self.author, Note)

    @ui.button(label="2 · Quitar roles de nivel", emoji="🧹", style=discord.ButtonStyle.red, row=0)
    async def Strip(self, interaction: discord.Interaction, _):
        from cogs.Modules.Community.vip import Credential

        S = await Settings(interaction.guild.id)
        if not L.Rewards(S):
            return await LaunchPanel.Open(interaction, self.author, "❌ Configura primero los roles por XP.")
        Cog, Guild = self.Cog(interaction), interaction.guild

        async def Do(i: discord.Interaction) -> str:
            return Cog.Start(Guild, "Quitar roles de nivel", lambda Job: Cog.StripRoles(Guild, Job))
        await interaction.response.send_modal(Credential(Do, f"Quitar los **{len(L.Rewards(S))}** roles de nivel a todo el mundo (el reinicio de la nueva era)."))

    @ui.button(label="3 · Dar Era Tatsu", emoji="🏛️", style=discord.ButtonStyle.blurple, row=0)
    async def Era(self, interaction: discord.Interaction, _):
        Cog, Guild = self.Cog(interaction), interaction.guild
        if not await Db()[L.TATSU].count_documents({"guild_id": Guild.id}):
            return await LaunchPanel.Open(interaction, self.author, "❌ Importa primero el ranking de Tatsu.")
        await LaunchPanel.Open(interaction, self.author, Cog.Start(Guild, "Dar rol Era Tatsu", lambda Job: Cog.GiveEra(Guild, Job)))

    @ui.button(label="4 · Activar / pausar XP", emoji="▶️", style=discord.ButtonStyle.green, row=1)
    async def Toggle(self, interaction: discord.Interaction, _):
        S = await Settings(interaction.guild.id)
        if not S["enabled"] and not S["channels"]:
            return await LaunchPanel.Open(interaction, self.author, "❌ Elige primero los canales que dan XP.")
        await Store().Set(interaction.guild.id, "levels", {"enabled": not S["enabled"]})
        await LaunchPanel.Open(interaction, self.author, "🟢 **XP activada.** Que empiece la nueva era." if not S["enabled"] else "⏸️ XP en pausa.")

    @ui.button(label="Actualizar", emoji="🔄", style=discord.ButtonStyle.grey, row=1)
    async def Refresh(self, interaction: discord.Interaction, _):
        await LaunchPanel.Open(interaction, self.author)

    @ui.button(label="Volver", emoji="⬅️", style=discord.ButtonStyle.grey, row=1)
    async def Back(self, interaction: discord.Interaction, _):
        await LevelsPanel.Open(interaction, self.author)
