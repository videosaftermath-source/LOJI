"""Staff applications through a ticket panel, the waiting list and /note staff (see core/applications.py)."""

import asyncio
import json
import logging
from datetime import datetime, timezone

import discord
from discord import app_commands, ui
from discord.ext import commands, tasks

from core import applications as A
from core.community import Store

logger = logging.getLogger(__name__)
LOJI_RED = discord.Color.from_rgb(150, 12, 18)
TICKETS, PANELS = "Tickets", "Panels"


def Db():
    from core.db import db

    return db


def Now() -> datetime:
    return datetime.now(timezone.utc)


def Aware(dt):
    return dt.replace(tzinfo=timezone.utc) if dt is not None and getattr(dt, "tzinfo", 1) is None else dt


async def Settings(guild_id: int) -> dict:
    """The saved settings, with the server's seeds where nothing was chosen yet."""
    S = dict((await Store().Get(guild_id))["applications"])
    for Key, Value in A.SEEDS.get(guild_id, {}).items():
        if S.get(Key) in (None, []):
            S[Key] = Value
    return S


def RoleIds(member) -> set[int]:
    return {R.id for R in getattr(member, "roles", [])}


async def SlotHolders(guild: discord.Guild, s: dict) -> tuple[discord.Role | None, list]:
    """The slot rank and who fills it, counted like the staff list (by each member's highest rank in that list)."""
    Role = guild.get_role(s.get("slot_role") or 0)
    if not Role:
        return None, []
    from core.staff.stafflist import Clean

    Docs = await Db()["Staff List"].find({"guild_id": guild.id}).to_list(length=None)
    Lists = {Clean(D.get("list")) for D in Docs if D.get("rank") == Role.id}
    Ranks = {int(D["rank"]) for D in Docs if D.get("rank") and Clean(D.get("list")) in Lists}
    if not Ranks:  # the rank isn't on any staff list: everyone wearing it counts
        return Role, list(Role.members)
    return Role, A.RankHolders(guild.members, Ranks, Role.id)


async def Close(client, ticket: dict, reason: str, by):
    client.dispatch("pticket_close", ticket["_id"], reason, by)


# ---------------- the application card ----------------


async def StaffHistory(guild_id: int, user_id: int) -> dict:
    Sanctions = await Db()["infractions"].find({"guild_id": {"$in": [guild_id, str(guild_id)]}, "staff": {"$in": [user_id, str(user_id)]}}).sort("timestamp", -1).to_list(length=50)
    Notes = await Db()[A.NOTES].find({"guild_id": guild_id, "user_id": user_id}).sort("at", -1).to_list(length=20)
    Profile = await Db()["StaffProfiles"].find_one({"guild_id": guild_id, "staff": user_id})
    return {"sanctions": Sanctions, "notes": Notes, "profile": Profile, "was_staff": bool(Sanctions or Notes or Profile)}


async def Points(guild: discord.Guild, user_id: int) -> tuple[int, int, int]:
    """(points this week, last week, total)."""
    from core import levels as L
    from core import weekly as W

    Config = await Store().Get(guild.id)
    S, Offset = Config["weekly"], Config["levels"].get("utc_offset") or 0
    This = W.CurrentWeek(L.Now(), S, Offset)
    Weeks = {D["week"]: int(D.get("xp") or 0) for D in await Db()[W.WEEK].find({"guild_id": guild.id, "user_id": user_id}).to_list(length=10)}
    Total = await Db()[L.LEVELS].find_one({"_id": f"{guild.id}:{user_id}"}, {"xp": 1})
    return Weeks.get(This, 0), Weeks.get(S.get("last_week"), 0) if S.get("last_week") else 0, int((Total or {}).get("xp") or 0)


async def CardEmbed(guild: discord.Guild, member: discord.Member, ticket: dict, answer: str) -> discord.Embed:
    Joined = Aware(getattr(member, "joined_at", None))
    Created = Aware(getattr(member, "created_at", None))
    This, Last, Total = await Points(guild, member.id)
    H = await StaffHistory(guild.id, member.id)
    embed = discord.Embed(title="📋 Postulación al staff", color=LOJI_RED, timestamp=Now())
    embed.set_author(name=f"{member.display_name} (@{member.name})", icon_url=member.display_avatar.url if getattr(member, "display_avatar", None) else None)
    if getattr(member, "display_avatar", None):
        embed.set_thumbnail(url=member.display_avatar.url)
    embed.add_field(name="Usuario", value=f"{member.mention}\n`{member.id}`", inline=True)
    embed.add_field(name="En el servidor", value=(A.Duration((Now() - Joined).total_seconds() / 86400) + f"\n<t:{int(Joined.timestamp())}:d>") if Joined else "¿?", inline=True)
    embed.add_field(name="Cuenta creada", value=f"<t:{int(Created.timestamp())}:R>" if Created else "¿?", inline=True)
    embed.add_field(name="Actividad (puntos)", value=f"Esta semana: **{This:,}**\nSemana pasada: **{Last:,}**\nTotal: **{Total:,}**".replace(",", "."), inline=True)
    if not H["was_staff"]:
        embed.add_field(name="¿Ya fue staff?", value="No hay registros: **es su primera vez**.", inline=True)
    else:
        P = H["profile"]
        Lines = ["**Sí, ya fue staff.**"]
        if P:
            Rank = guild.get_role(P.get("rank") or 0)
            Since = Aware(P.get("since"))
            Lines.append(f"Último rango: {Rank.mention if Rank else '¿?'}" + (f" (desde <t:{int(Since.timestamp())}:d>)" if Since else "")
                         + (" · perfil **activo**" if P.get("active") else " · perfil archivado"))
        embed.add_field(name="¿Ya fue staff?", value="\n".join(Lines), inline=True)
        Sanctions = H["sanctions"]
        Valid = [S for S in Sanctions if not S.get("voided")]
        Text = "\n".join(A.SanctionLine(S) for S in Sanctions[:8]) or "Ninguna."
        if len(Sanctions) > 8:
            Text += f"\n…y {len(Sanctions) - 8} más"
        embed.add_field(name=f"⚠️ Sanciones ({len(Valid)} vigentes de {len(Sanctions)})", value=Text[:1024], inline=False)
        Notes = "\n".join(f"• {N['text'][:200]} — <@{N['author']}> <t:{int(Aware(N['at']).timestamp())}:d>" for N in H["notes"][:5]) or "Ninguna."
        embed.add_field(name=f"📝 Notas del staff ({len(H['notes'])})", value=Notes[:1024], inline=False)
    embed.add_field(name="Respuestas", value=(answer[:1020] + "…") if len(answer) > 1024 else (answer or "*(sin texto)*"), inline=False)
    Channel = guild.get_channel(ticket.get("ChannelID") or 0)
    embed.set_footer(text=f"Ticket #{getattr(Channel, 'name', '?')} · solo Consejo Supremo y Shogun deciden")
    return embed


# ---------------- buttons ----------------


class AppButton(ui.DynamicItem[ui.Button], template=r"app:(?P<act>send|wait|close|ok|no):(?P<id>[A-Za-z0-9]{6,24})"):
    LABELS = {
        "send": ("Enviar postulación", "📨", discord.ButtonStyle.green),
        "wait": ("Avísame cuando haya cupo", "🔔", discord.ButtonStyle.blurple),
        "close": ("Cerrar ticket", "🔒", discord.ButtonStyle.grey),
        "ok": ("Aprobar", "✅", discord.ButtonStyle.green),
        "no": ("Rechazar", "✖️", discord.ButtonStyle.red),
    }

    def __init__(self, act: str, ticket_id: str):
        Label, Emoji, Style = self.LABELS[act]
        super().__init__(ui.Button(label=Label, emoji=Emoji, style=Style, custom_id=f"app:{act}:{ticket_id}"))
        self.act, self.ticket_id = act, ticket_id

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["act"], match["id"])

    async def callback(self, interaction: discord.Interaction):
        Cog = interaction.client.get_cog("Applications")
        if Cog:
            await Cog.Press(interaction, self.act, A.TicketKey(self.ticket_id))


def Buttons(ticket_id, *acts) -> ui.View:
    View = ui.View(timeout=None)
    for Act in acts:
        View.add_item(AppButton(Act, str(ticket_id)))
    return View


class RejectModal(ui.Modal, title="Rechazar postulación"):
    def __init__(self, cog, ticket_id):
        super().__init__()
        self.cog, self.ticket_id = cog, ticket_id
        self.reason = ui.TextInput(label="Motivo (le llega por MD; opcional)", style=discord.TextStyle.paragraph, required=False, max_length=800)
        self.add_item(self.reason)

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.Reject(interaction, self.ticket_id, self.reason.value.strip())


# ---------------- the cog ----------------


class Applications(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
        self.locks: dict[str, asyncio.Lock] = {}
        self.Waitlist.start()

    async def cog_load(self):
        self.client.add_dynamic_items(AppButton)

    def cog_unload(self):
        self.Waitlist.cancel()

    # ----- 1. the ticket opens -----

    @commands.Cog.listener()
    async def on_pticket_opened(self, ticket_id, channel):
        Ticket = await Db()[TICKETS].find_one({"_id": ticket_id})
        if not Ticket:
            return
        S = await Settings(channel.guild.id)
        if not S["enabled"] or not S.get("panel") or Ticket.get("panel") != S["panel"]:
            return
        try:
            Msg = await self.SendIntro(channel, S, ticket_id, Ticket)
        except Exception as e:
            return logger.warning(f"[Applications] Couldn't post the application in {channel.id}: {e!r}")
        await Db()[TICKETS].update_one({"_id": ticket_id}, {"$set": {"application": {"state": "open", "intro": Msg}}})

    async def SendIntro(self, channel, s: dict, ticket_id, ticket: dict) -> int:
        from core.community import FillJson

        Values = {"usuario": f"<@{ticket.get('UserID')}>", "servidor": channel.guild.name}
        Data = json.loads(s["intro"]) if s.get("intro") else A.INTRO
        Data = FillJson(Data, Values)
        if isinstance(Data, dict) and Data.get("embeds"):
            Embeds = [discord.Embed.from_dict(E) for E in Data["embeds"][:10]]
            Msg = await channel.send(content=Data.get("content") or None, embeds=Embeds, view=Buttons(ticket_id, "send"),
                                     allowed_mentions=discord.AllowedMentions(users=True, roles=False, everyone=False))
            return Msg.id
        # Components V2: the button goes in an action row at the end.
        from discord.http import Route

        Components = list(Data.get("components") if isinstance(Data, dict) else Data)
        Components.append({"type": 1, "components": [{"type": 2, "style": 3, "label": "Enviar postulación", "emoji": {"name": "📨"}, "custom_id": f"app:send:{ticket_id}"}]})
        Sent = await self.client.http.request(Route("POST", "/channels/{channel_id}/messages", channel_id=channel.id),
                                              json={"flags": 32768, "components": Components, "allowed_mentions": {"parse": ["users"]}})
        return int(Sent["id"])

    # ----- buttons -----

    async def Press(self, interaction: discord.Interaction, act: str, ticket_id):
        Ticket = await Db()[TICKETS].find_one({"_id": ticket_id})
        if not Ticket or Ticket.get("closed"):
            return await interaction.response.send_message("Este ticket ya está cerrado.", ephemeral=True)
        S = await Settings(interaction.guild.id)
        App = Ticket.get("application") or {}
        if act in ("send", "wait", "close"):
            if interaction.user.id != int(Ticket.get("UserID") or 0):
                return await interaction.response.send_message("Solo quien postula puede usar este botón.", ephemeral=True)
            if act == "send":
                return await self.Submit(interaction, Ticket, S)
            if App.get("state") != "full":
                return await interaction.response.send_message("Esto ya no está disponible.", ephemeral=True)
            if act == "wait":
                await Db()[A.WAITLIST].update_one({"guild_id": interaction.guild.id, "user_id": interaction.user.id},
                                                  {"$setOnInsert": {"since": Now()}, "$set": {"notified": None}}, upsert=True)
                await Db()[TICKETS].update_one({"_id": ticket_id}, {"$set": {"application.state": "waitlist"}})
                await interaction.response.edit_message(view=None)
                await interaction.followup.send("🔔 Listo: te escribo por **MD** en cuanto se libere un cupo, y podrás volver a postularte. Cierro este ticket.")
                return await Close(self.client, Ticket, "Postulación: cupos llenos, en lista de espera", interaction.user)
            await Db()[TICKETS].update_one({"_id": ticket_id}, {"$set": {"application.state": "closed"}})
            await interaction.response.edit_message(view=None)
            await interaction.followup.send("🔒 Entendido, cierro el ticket. ¡Gracias por tu interés!")
            return await Close(self.client, Ticket, "Postulación: cupos llenos, el usuario cerró el ticket", interaction.user)
        # Approve / reject: reviewers only.
        if not A.IsReviewer(RoleIds(interaction.user), S):
            return await interaction.response.send_message("Solo el **Consejo Supremo** y el **Shogun** pueden decidir las postulaciones.", ephemeral=True)
        if App.get("state") != "review":
            return await interaction.response.send_message("Esta postulación ya se decidió.", ephemeral=True)
        if act == "no":
            return await interaction.response.send_modal(RejectModal(self, ticket_id))
        await self.Approve(interaction, Ticket, S)

    # ----- 2. the applicant sends it -----

    async def Submit(self, interaction: discord.Interaction, ticket: dict, s: dict):
        App = ticket.get("application") or {}
        if App.get("state") not in (None, "open"):
            return await interaction.response.send_message("Tu postulación ya fue enviada.", ephemeral=True)
        Channel = interaction.channel
        After = discord.Object(App["intro"]) if App.get("intro") else None
        Lines = []
        async for M in Channel.history(limit=200, after=After, oldest_first=True):
            if M.author.id == interaction.user.id:
                Lines.append(M.content + "".join(f"\n{F.url}" for F in M.attachments))
        Answer = A.CleanAnswer(Lines)
        if not Answer:
            return await interaction.response.send_message("Primero responde a las preguntas **en este canal**, y luego pulsa el botón.", ephemeral=True)
        async with self.locks.setdefault(str(ticket["_id"]), asyncio.Lock()):
            Done = await Db()[TICKETS].update_one({"_id": ticket["_id"], "application.state": {"$in": [None, "open"]}},
                                                  {"$set": {"application.state": "checking", "application.answer": Answer, "application.sent_at": Now()}})
            if not Done.modified_count:
                return await interaction.response.send_message("Tu postulación ya fue enviada.", ephemeral=True)
        await interaction.response.edit_message(view=None)
        await interaction.followup.send(f"✅ {interaction.user.mention}, **tu solicitud ha sido recibida.**")
        Role, Holders = await SlotHolders(interaction.guild, s)
        if Role and A.FreeSlots(len(Holders), s["slots"]) <= 0:
            await Db()[TICKETS].update_one({"_id": ticket["_id"]}, {"$set": {"application.state": "full"}})
            return await interaction.followup.send(
                f"Ahora mismo los cupos de {Role.mention} están **llenos** ({len(Holders)}/{s['slots']}).\n"
                "¿Quieres que te avise por MD cuando se libere uno, o prefieres cerrar el ticket?",
                view=Buttons(ticket["_id"], "wait", "close"), allowed_mentions=discord.AllowedMentions.none())
        await self.SendCard(interaction.guild, interaction.user, ticket, s, Answer, interaction.channel)

    async def SendCard(self, guild, member, ticket: dict, s: dict, answer: str, channel):
        Review = guild.get_channel(s.get("review_channel") or 0)
        if not Review:
            await Db()[TICKETS].update_one({"_id": ticket["_id"]}, {"$set": {"application.state": "review"}})
            return logger.warning(f"[Applications] No review channel in {guild.id}")
        Msg = await Review.send(embed=await CardEmbed(guild, member, ticket, answer), view=Buttons(ticket["_id"], "ok", "no"),
                                allowed_mentions=discord.AllowedMentions.none())
        await Db()[TICKETS].update_one({"_id": ticket["_id"]}, {"$set": {"application.state": "review", "application.card": [Review.id, Msg.id]}})
        await channel.send("El equipo revisará tu postulación y te responderemos por **MD**. Ten los MD abiertos.")

    # ----- 3. the decision -----

    async def Finish(self, interaction: discord.Interaction, ticket: dict, state: str, note: str):
        Done = await Db()[TICKETS].update_one({"_id": ticket["_id"], "application.state": "review"},
                                              {"$set": {"application.state": state, "application.by": interaction.user.id, "application.at": Now()}})
        if not Done.modified_count:
            return False
        Message = interaction.message
        if Message and Message.embeds:
            E = Message.embeds[0]
            E.color = discord.Color.green() if state == "approved" else discord.Color.dark_grey()
            E.add_field(name="Decisión", value=note[:1024], inline=False)
            try:
                await Message.edit(embed=E, view=None)
            except discord.HTTPException:
                pass
        return True

    async def Approve(self, interaction: discord.Interaction, ticket: dict, s: dict):
        Guild = interaction.guild
        Member = Guild.get_member(int(ticket.get("UserID") or 0))
        if not Member:
            return await interaction.response.send_message("Esa persona ya no está en el servidor.", ephemeral=True)
        await interaction.response.defer()
        if not await self.Finish(interaction, ticket, "approved", f"✅ Aprobada por {interaction.user.mention} <t:{int(Now().timestamp())}:R>"):
            return await interaction.followup.send("Esta postulación ya se decidió.", ephemeral=True)
        Roles = [R for R in (Guild.get_role(I) for I in s.get("roles") or []) if R and not R.managed]
        Failed = ""
        try:
            if Roles:
                await Member.add_roles(*Roles, reason=f"Postulación aprobada por {interaction.user}")
        except discord.HTTPException as e:
            Failed = f"\n⚠️ No pude dar los roles ({e.text or e}). Dáselos a mano."
        Names = {R.id: R.name for R in Guild.roles}
        Text = A.RolesAsNames(s.get("welcome") or A.WELCOME, Names).replace("{usuario}", Member.mention).replace("{servidor}", Guild.name)
        Dm = "y le mandé la bienvenida por MD"
        try:
            await Member.send(Text[:2000], allowed_mentions=discord.AllowedMentions.none())
        except discord.HTTPException:
            Dm = "pero **no pude mandarle el MD** (los tiene cerrados)"
        await Db()[A.WAITLIST].delete_one({"guild_id": Guild.id, "user_id": Member.id})
        await interaction.followup.send(f"✅ {Member.mention} ya es staff: le di {', '.join(R.mention for R in Roles) or 'ningún rol'} {Dm}.{Failed}",
                                        allowed_mentions=discord.AllowedMentions.none())
        Channel = Guild.get_channel(ticket.get("ChannelID") or 0)
        if Channel:
            try:
                await Channel.send(f"🎉 {Member.mention}, **tu postulación fue aprobada.** Revisa tus MD. Cierro el ticket.")
            except discord.HTTPException:
                pass
        await Close(self.client, ticket, "Postulación aprobada", interaction.user)

    async def Reject(self, interaction: discord.Interaction, ticket_id, reason: str):
        Ticket = await Db()[TICKETS].find_one({"_id": ticket_id})
        if not Ticket:
            return await interaction.response.send_message("No encuentro el ticket.", ephemeral=True)
        await interaction.response.defer()
        Note = f"✖️ Rechazada por {interaction.user.mention} <t:{int(Now().timestamp())}:R>" + (f"\n> {reason}" if reason else "")
        if not await self.Finish(interaction, Ticket, "rejected", Note):
            return await interaction.followup.send("Esta postulación ya se decidió.", ephemeral=True)
        Guild = interaction.guild
        Member = Guild.get_member(int(Ticket.get("UserID") or 0))
        Dm = "Le avisé por MD."
        if Member:
            try:
                await Member.send(f"Hola {Member.display_name}. Gracias por postularte al staff de **{Guild.name}**, pero esta vez tu postulación "
                                  "**no fue aceptada**." + (f"\n> {reason}" if reason else "") + "\nPuedes volver a intentarlo más adelante.")
            except discord.HTTPException:
                Dm = "**No pude avisarle por MD** (los tiene cerrados)."
        else:
            Dm = "Ya no está en el servidor."
        await interaction.followup.send(f"Postulación de <@{Ticket.get('UserID')}> rechazada. {Dm}", allowed_mentions=discord.AllowedMentions.none())
        await Close(self.client, Ticket, "Postulación rechazada", interaction.user)

    # ----- the waiting list -----

    @tasks.loop(minutes=30)
    async def Waitlist(self):
        for Guild in self.client.guilds:
            try:
                await self.CheckWaitlist(Guild)
            except Exception as e:
                logger.warning(f"[Applications] Waiting list check failed in {Guild.id}: {e!r}")

    @Waitlist.before_loop
    async def BeforeWaitlist(self):
        await self.client.wait_until_ready()

    async def CheckWaitlist(self, guild: discord.Guild) -> int:
        S = await Settings(guild.id)
        Role, Holders = await SlotHolders(guild, S)
        if not S["enabled"] or not Role:
            return 0
        Free = A.FreeSlots(len(Holders), S["slots"])
        if not Free:
            return 0
        Waiting = await Db()[A.WAITLIST].find({"guild_id": guild.id, "notified": None}).sort("since", 1).to_list(length=Free)
        Panel = await Db()[PANELS].find_one({"guild": guild.id, "name": S.get("panel")}) or {}
        Where = f" en <#{Panel['ChannelID']}>" if Panel.get("ChannelID") else ""
        Sent = 0
        for W in Waiting:
            Member = guild.get_member(W["user_id"])
            if Member:
                try:
                    await Member.send(f"🔔 ¡Se liberó un cupo en el staff de **{guild.name}**! Si sigues interesado/a, abre una postulación{Where}.")
                    Sent += 1
                except discord.HTTPException:
                    pass
            await Db()[A.WAITLIST].update_one({"_id": W["_id"]}, {"$set": {"notified": Now()}})
        return Sent

    # ----- /note staff -----

    note = app_commands.Group(name="note", description="Notas internas del staff (Consejo Supremo y Shogun)", guild_only=True)

    async def Reviewer(self, interaction: discord.Interaction) -> bool:
        if A.IsReviewer(RoleIds(interaction.user), await Settings(interaction.guild.id)):
            return True
        await interaction.response.send_message("Solo el **Consejo Supremo** y el **Shogun** pueden ver y escribir notas del staff.", ephemeral=True)
        return False

    @note.command(name="staff", description="Guarda una nota sobre alguien del staff (por ejemplo, al retirarse)")
    @app_commands.describe(usuario="Sobre quién", nota="La nota (solo la ven Consejo Supremo y Shogun)")
    async def note_staff(self, interaction: discord.Interaction, usuario: discord.User, nota: app_commands.Range[str, 1, A.NOTE_MAX]):
        if not await self.Reviewer(interaction):
            return
        await Db()[A.NOTES].insert_one({"guild_id": interaction.guild.id, "user_id": usuario.id, "author": interaction.user.id, "text": nota.strip(), "at": Now()})
        Count = await Db()[A.NOTES].count_documents({"guild_id": interaction.guild.id, "user_id": usuario.id})
        await interaction.response.send_message(f"📝 Nota guardada sobre {usuario.mention} ({Count} en total). Saldrá en su ficha si vuelve a postularse.",
                                                ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    @note.command(name="ver", description="Las notas del staff sobre alguien")
    async def note_ver(self, interaction: discord.Interaction, usuario: discord.User):
        if not await self.Reviewer(interaction):
            return
        Notes = await Db()[A.NOTES].find({"guild_id": interaction.guild.id, "user_id": usuario.id}).sort("at", -1).to_list(length=25)
        embed = discord.Embed(title=f"📝 Notas sobre {usuario.display_name}", color=LOJI_RED)
        embed.description = "\n\n".join(f"`{I}` {N['text']}\n-# <@{N['author']}> · <t:{int(Aware(N['at']).timestamp())}:f>" for I, N in enumerate(Notes, 1))[:4000] or "No hay notas."
        embed.set_footer(text="Borra una con /note borrar usuario numero")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @note.command(name="borrar", description="Borra una nota (el número sale en /note ver)")
    async def note_borrar(self, interaction: discord.Interaction, usuario: discord.User, numero: app_commands.Range[int, 1, 25]):
        if not await self.Reviewer(interaction):
            return
        Notes = await Db()[A.NOTES].find({"guild_id": interaction.guild.id, "user_id": usuario.id}).sort("at", -1).to_list(length=25)
        if numero > len(Notes):
            return await interaction.response.send_message("No hay una nota con ese número.", ephemeral=True)
        await Db()[A.NOTES].delete_one({"_id": Notes[numero - 1]["_id"]})
        await interaction.response.send_message(f"🗑️ Nota `{numero}` borrada.", ephemeral=True)

    # ----- /postulaciones configurar -----

    postulaciones = app_commands.Group(name="postulaciones", description="Postulaciones al staff por ticket", guild_only=True)

    @postulaciones.command(name="configurar", description="Panel, canal de revisión, cupos, roles y mensajes de las postulaciones")
    async def configurar(self, interaction: discord.Interaction):
        S = await Settings(interaction.guild.id)
        if not (A.IsReviewer(RoleIds(interaction.user), S) or interaction.user.guild_permissions.administrator):
            return await interaction.response.send_message("Solo el Consejo Supremo, el Shogun o la administración.", ephemeral=True)
        await ConfigPanel.Open(interaction, interaction.user)

    @postulaciones.command(name="espera", description="Quién está en la lista de espera de cupos")
    async def espera(self, interaction: discord.Interaction):
        if not await self.Reviewer(interaction):
            return
        Docs = await Db()[A.WAITLIST].find({"guild_id": interaction.guild.id}).sort("since", 1).to_list(length=50)
        Lines = [f"`{I}` <@{D['user_id']}> · desde <t:{int(Aware(D['since']).timestamp())}:d>" + (" · avisado ✅" if D.get("notified") else "") for I, D in enumerate(Docs, 1)]
        await interaction.response.send_message(embed=discord.Embed(title="🔔 Lista de espera", color=LOJI_RED, description="\n".join(Lines)[:4000] or "Nadie en espera."), ephemeral=True)


# ---------------- config panel ----------------


async def ConfigEmbed(guild: discord.Guild) -> discord.Embed:
    S = await Settings(guild.id)
    Review = guild.get_channel(S.get("review_channel") or 0)
    embed = discord.Embed(title="📋 Postulaciones al staff", color=LOJI_RED)
    embed.description = (("🟢 **Activas**" if S["enabled"] else "⏸️ **Pausadas**")
                         + "\nUn panel de tickets se convierte en el de postulaciones: preguntas, confirmación, cupos, ficha para revisar y bienvenida.")
    embed.add_field(name="Panel de tickets", value=f"`{S['panel']}`" if S.get("panel") else "*sin elegir*", inline=True)
    embed.add_field(name="Canal de revisión", value=Review.mention if Review else "*sin elegir*", inline=True)
    Role, Holders = await SlotHolders(guild, S)
    Count = f" (ahora {len(Holders)}/{S['slots']}, contando solo a quien tiene ese rango como el más alto de la staff list)" if Role else ""
    embed.add_field(name="Cupos", value=f"{Role.mention if Role else '*sin rol*'}: **{S['slots']}**{Count}", inline=True)
    embed.add_field(name="Roles al aprobar", value=" ".join(f"<@&{R}>" for R in S.get("roles") or []) or "*ninguno*", inline=True)
    embed.add_field(name="Deciden", value=" ".join(f"<@&{R}>" for R in S.get("reviewers") or []) or "*nadie*", inline=True)
    embed.add_field(name="Mensajes", value=("Preguntas: **propias** (JSON)" if S.get("intro") else "Preguntas: **las de ejemplo**") + "\nBienvenida por MD: " + ("**propia**" if S.get("welcome") != A.WELCOME else "**la de LOJI**"), inline=True)
    return embed


class ConfigPanel(ui.View):
    def __init__(self, author, panels: list[str], s: dict):
        super().__init__(timeout=600)
        self.author = author
        if panels:
            Pick = ui.Select(placeholder="Panel de tickets para postulaciones", row=0,
                             options=[discord.SelectOption(label=P[:100], value=P[:100], default=P == s.get("panel")) for P in panels[:25]])
            Pick.callback = self.SetPanel
            self.add_item(Pick)
        Review = ui.ChannelSelect(placeholder="Canal privado de revisión", channel_types=[discord.ChannelType.text], row=1,
                                  default_values=[discord.Object(s["review_channel"])] if s.get("review_channel") else [])
        Review.callback = self.Saver("review_channel", single=True)
        self.add_item(Review)
        Slot = ui.RoleSelect(placeholder="Rango cuyos cupos se cuentan (helpers)", row=2, min_values=0, max_values=1,
                             default_values=[discord.Object(s["slot_role"])] if s.get("slot_role") else [])
        Slot.callback = self.Saver("slot_role", single=True)
        self.add_item(Slot)
        Give = ui.RoleSelect(placeholder="Roles que se dan al aprobar", row=3, min_values=0, max_values=5,
                             default_values=[discord.Object(R) for R in s.get("roles") or []])
        Give.callback = self.Saver("roles")
        self.add_item(Give)

    @classmethod
    async def Open(cls, interaction: discord.Interaction, author, note: str | None = None):
        Panels = [P["name"] for P in await Db()[PANELS].find({"guild": interaction.guild.id, "type": "single"}).to_list(length=50) if P.get("name")]
        View = cls(author, Panels, await Settings(interaction.guild.id))
        Embed = await ConfigEmbed(interaction.guild)
        if interaction.response.is_done():
            return await interaction.edit_original_response(content=note, embed=Embed, view=View)
        if interaction.type in (discord.InteractionType.component, discord.InteractionType.modal_submit) and interaction.message:
            return await interaction.response.edit_message(content=note, embed=Embed, view=View)
        await interaction.response.send_message(content=note, embed=Embed, view=View, ephemeral=True)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author.id:
            await interaction.response.send_message("Este panel no es tuyo.", ephemeral=True)
            return False
        return True

    async def SetPanel(self, interaction: discord.Interaction):
        await Store().Set(interaction.guild.id, "applications", {"panel": interaction.data["values"][0]})
        await ConfigPanel.Open(interaction, self.author, "✅ Panel guardado.")

    def Saver(self, key: str, single: bool = False):
        async def Save(interaction: discord.Interaction):
            Values = [int(V) for V in interaction.data.get("values") or []]
            await Store().Set(interaction.guild.id, "applications", {key: (Values[0] if Values else None) if single else Values})
            await ConfigPanel.Open(interaction, self.author, "✅ Guardado.")
        return Save

    @ui.button(label="Activar / pausar", emoji="⏯️", style=discord.ButtonStyle.green, row=4)
    async def Toggle(self, interaction: discord.Interaction, _):
        S = await Settings(interaction.guild.id)
        if not S["enabled"] and not (S.get("panel") and S.get("review_channel")):
            return await interaction.response.send_message("Antes elige el **panel** y el **canal de revisión**.", ephemeral=True)
        await Store().Set(interaction.guild.id, "applications", {"enabled": not S["enabled"]})
        await ConfigPanel.Open(interaction, self.author, "✅ Postulaciones " + ("pausadas." if S["enabled"] else "activadas."))

    @ui.button(label="Cupos y quién decide", emoji="🔢", style=discord.ButtonStyle.blurple, row=4)
    async def Slots(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(SlotsModal(self.author, await Settings(interaction.guild.id)))

    @ui.button(label="Preguntas (JSON)", emoji="📝", style=discord.ButtonStyle.blurple, row=4)
    async def Intro(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(IntroModal(self.author))

    @ui.button(label="Bienvenida", emoji="👋", style=discord.ButtonStyle.blurple, row=4)
    async def Welcome(self, interaction: discord.Interaction, _):
        await interaction.response.send_modal(WelcomeModal(self.author, (await Settings(interaction.guild.id)).get("welcome") or A.WELCOME))


class SlotsModal(ui.Modal, title="Cupos y quién decide"):
    def __init__(self, author, s: dict):
        super().__init__()
        self.author = author
        self.slots = ui.TextInput(label="Cupos del rango (por ejemplo, 8 helpers)", default=str(s["slots"]), max_length=3)
        self.add_item(self.slots)
        self.reviewers = ui.RoleSelect(min_values=1, max_values=5, default_values=[discord.Object(R) for R in s.get("reviewers") or []])
        self.add_item(ui.Label(text="Quién aprueba, rechaza y maneja las notas", component=self.reviewers))

    async def on_submit(self, interaction: discord.Interaction):
        try:
            Slots = int(self.slots.value.strip())
            assert 0 <= Slots <= 500
        except (ValueError, AssertionError):
            return await interaction.response.send_message("❌ Los cupos tienen que ser un número del 0 al 500.", ephemeral=True)
        await Store().Set(interaction.guild.id, "applications", {"slots": Slots, "reviewers": [R.id for R in self.reviewers.values]})
        await ConfigPanel.Open(interaction, self.author, "✅ Guardado.")


class IntroModal(ui.Modal, title="Mensaje de postulación"):
    def __init__(self, author):
        super().__init__()
        self.author = author
        self.add_item(ui.TextDisplay("Sube o pega el JSON del mensaje (sale de `/embed exportar`): embeds o Components V2. "
                                     "LOJI añade el botón **📨 Enviar postulación**. Variables: `{usuario}` `{servidor}`. "
                                     "Envíalo **vacío** para volver a las preguntas de ejemplo."))
        self.text = ui.TextInput(label="JSON", style=discord.TextStyle.paragraph, required=False, max_length=4000)
        self.add_item(self.text)
        self.file = ui.FileUpload(min_values=0, max_values=1, required=False)
        self.add_item(ui.Label(text="O sube un archivo .json", component=self.file))

    async def on_submit(self, interaction: discord.Interaction):
        from core.community import ParseCardJson

        Text = self.text.value.strip()
        if self.file.values:
            Text = (await self.file.values[0].read()).decode("utf-8", "replace").strip()
        if not Text:
            await Store().Set(interaction.guild.id, "applications", {"intro": None})
            return await ConfigPanel.Open(interaction, self.author, "✅ Vuelven las preguntas de ejemplo.")
        try:
            Data = json.loads(Text)
            if isinstance(Data, dict) and Data.get("embeds"):
                for E in Data["embeds"][:10]:
                    discord.Embed.from_dict(E)
            else:
                ParseCardJson(Text)
        except Exception as e:
            return await interaction.response.send_message(f"❌ {e}"[:1900], ephemeral=True)
        await Store().Set(interaction.guild.id, "applications", {"intro": Text})
        await ConfigPanel.Open(interaction, self.author, "✅ Mensaje de postulación guardado.")


class WelcomeModal(ui.Modal, title="Bienvenida por MD al aprobar"):
    def __init__(self, author, current: str):
        super().__init__()
        self.author = author
        self.add_item(ui.TextDisplay("Variables: `{usuario}` `{servidor}`. Las menciones de rol se cambian por el nombre del rol (en MD no funcionan)."))
        self.text = ui.TextInput(label="Texto (vacío = el de LOJI)", style=discord.TextStyle.paragraph,
                                 default=current[:2000], required=False, max_length=2000)
        self.add_item(self.text)

    async def on_submit(self, interaction: discord.Interaction):
        await Store().Set(interaction.guild.id, "applications", {"welcome": self.text.value.strip() or A.WELCOME})
        await ConfigPanel.Open(interaction, self.author, "✅ Bienvenida guardada.")


async def setup(client: commands.Bot) -> None:
    await client.add_cog(Applications(client))
