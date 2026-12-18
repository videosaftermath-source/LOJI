"""Drops (core/drops.py): LOJI's side. They are made from the website (Entretenimiento → Drops)."""

import logging

import discord
from discord import ui
from discord.ext import commands, tasks

from core import drops as D

logger = logging.getLogger(__name__)
NONE = {"parse": []}


def Db():
    from core.db import db

    return db


async def Send(http, channel_id: int, components: list[dict], mentions: dict | None = None, reply_to: int | None = None) -> dict:
    from discord.http import Route

    Payload = {"flags": 1 << 15, "components": components, "allowed_mentions": mentions or NONE}
    if reply_to:
        Payload["message_reference"] = {"message_id": reply_to, "fail_if_not_exists": False}
    return await http.request(Route("POST", "/channels/{channel_id}/messages", channel_id=channel_id), json=Payload)


async def Edit(http, channel_id: int, message_id: int, components: list[dict]):
    from discord.http import Route

    await http.request(Route("PATCH", "/channels/{channel_id}/messages/{message_id}", channel_id=channel_id, message_id=message_id),
                       json={"flags": 1 << 15, "components": components, "allowed_mentions": NONE})


class DropButton(ui.DynamicItem[ui.Button], template=r"drop:(?P<id>[A-Z0-9]{8}):(?P<act>claim|join)"):
    def __init__(self, drop_id: str, act: str):
        super().__init__(ui.Button(label="¡Mío!" if act == "claim" else "Participar", custom_id=f"drop:{drop_id}:{act}"))
        self.drop_id, self.act = drop_id, act

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["id"], match["act"])

    async def callback(self, interaction: discord.Interaction):
        Cog = interaction.client.get_cog("Drops")
        if not Cog:
            return await interaction.response.send_message("Los drops no están cargados ahora mismo.", ephemeral=True)
        await (Cog.Claim(interaction, self.drop_id) if self.act == "claim" else Cog.Join(interaction, self.drop_id))


class Drops(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
        self.words: dict[int, str] = {}  # channel -> the live "palabra" drop there
        self.Loop.start()

    async def cog_load(self):
        self.client.add_dynamic_items(DropButton)

    def cog_unload(self):
        self.Loop.cancel()

    # ---------- creating (from the website) ----------

    async def Create(self, guild: discord.Guild, author, drop: dict, channel_id: int, announce_id: int | None,
                     ping_id: int | None, json_text: str | None) -> tuple[dict | None, str]:
        """drop: core.drops.Check's result. Posts the announcement (if any) and schedules the signal."""
        from core.economy.shop import NewId

        Channel = guild.get_channel(channel_id or 0)
        if not isinstance(Channel, (discord.TextChannel, discord.Thread)):
            return None, "Elige el canal del drop."
        Doc = {"_id": NewId(8), "guild_id": guild.id, "host": author.id, **drop, "channel_id": Channel.id, "json": json_text or None,
               "role": drop.get("role"), "status": "scheduled", "winners": [], "entries": [], "tried": [], "created_at": D.Now(),
               "announce": None, "signal": None}
        Announce = guild.get_channel(announce_id or 0) if announce_id else None
        Ping = guild.get_role(ping_id or 0) if ping_id else None
        if Announce:
            try:
                Sent = await Send(self.client.http, Announce.id, D.Announcement(Doc))
                Doc["announce"] = {"channel": Announce.id, "id": int(Sent["id"])}
                if Ping:
                    await Announce.send(Ping.mention, allowed_mentions=discord.AllowedMentions(roles=[Ping], everyone=Ping.is_default()))
            except ValueError as e:
                return None, f"El diseño no sirve: {e}"
            except discord.HTTPException as e:
                return None, f"No pude publicar el anuncio en #{Announce.name}: {e.text or e}"
        Doc["ping"] = Ping.id if Ping else None
        await Db()[D.DROPS].insert_one(Doc)
        if D.Aware(Doc["at"]) <= D.Now():
            await self.Start(Doc)
        Where = f"#{Channel.name}"
        return Doc, (f"¡Drop soltado en {Where}!" if Doc["status"] == "live" or D.Aware(Doc["at"]) <= D.Now()
                     else f"Drop programado en {Where} para <t:{int(D.Aware(Doc['at']).timestamp())}:f>.")

    # ---------- the moment ----------

    async def Start(self, drop: dict):
        Doc = await Db()[D.DROPS].find_one_and_update({"_id": drop["_id"], "status": "scheduled"},
                                                      {"$set": {"status": "live", "started_at": D.Now()}}, return_document=True)
        if not Doc:
            return
        Guild = self.client.get_guild(Doc["guild_id"])
        Channel = Guild.get_channel(Doc["channel_id"]) if Guild else None
        if not Channel:
            return await Db()[D.DROPS].update_one({"_id": Doc["_id"]}, {"$set": {"status": "cancelled", "why": "sin canal"}})
        Ping = Guild.get_role(Doc.get("ping") or 0) if not Doc.get("announce") else None  # no announcement: ping now
        try:
            Sent = await Send(self.client.http, Channel.id, D.Signal(Doc))
            if Ping:
                await Channel.send(Ping.mention, allowed_mentions=discord.AllowedMentions(roles=[Ping], everyone=Ping.is_default()))
        except discord.HTTPException as e:
            logger.warning(f"[Drops] Couldn't drop {Doc['_id']}: {e}")
            return await Db()[D.DROPS].update_one({"_id": Doc["_id"]}, {"$set": {"status": "cancelled", "why": str(e)[:200]}})
        await Db()[D.DROPS].update_one({"_id": Doc["_id"]}, {"$set": {"signal": {"channel": Channel.id, "id": int(Sent["id"])}}})
        if Doc["mode"] == "palabra":
            self.words[Channel.id] = Doc["_id"]

    async def Redraw(self, drop: dict):
        Ref = drop.get("signal")
        if not Ref:
            return
        try:
            await Edit(self.client.http, Ref["channel"], Ref["id"], D.Signal(drop, len(drop.get("entries") or [])))
        except discord.HTTPException as e:
            logger.warning(f"[Drops] Couldn't update {drop['_id']}: {e}")

    async def Win(self, drop_id: str, user_id: int) -> dict | None:
        """Adds a winner if there's still room (never more than winners_count, even with two at once)."""
        Doc = await Db()[D.DROPS].find_one({"_id": drop_id})
        if not Doc:
            return None
        return await Db()[D.DROPS].find_one_and_update(
            {"_id": drop_id, "status": "live", "winners": {"$ne": user_id}, f"winners.{int(Doc['winners_count']) - 1}": {"$exists": False}},
            {"$push": {"winners": user_id}}, return_document=True)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        Id = self.words.get(message.channel.id)
        if not Id or message.author.bot or not message.guild:
            return
        # one try each: only your first message after the signal counts
        Doc = await Db()[D.DROPS].find_one_and_update({"_id": Id, "status": "live", "tried": {"$ne": message.author.id}},
                                                      {"$push": {"tried": message.author.id}})
        if not Doc or not D.Matches(message.content, Doc["keyword"]):
            return
        Won = await self.Win(Id, message.author.id)
        if not Won:
            return
        try:
            await message.add_reaction("🎁")
        except discord.HTTPException:
            pass
        if D.Full(Won):
            await self.Close(Won)

    async def Claim(self, interaction: discord.Interaction, drop_id: str):
        Doc = await Db()[D.DROPS].find_one({"_id": drop_id})
        if not Doc or Doc["status"] != "live":
            return await interaction.response.send_message("Este drop ya se cerró.", ephemeral=True)
        if interaction.user.id in (Doc.get("winners") or []):
            return await interaction.response.send_message("¡Ya es tuyo!", ephemeral=True)
        Won = await self.Win(drop_id, interaction.user.id)
        if not Won:
            return await interaction.response.send_message("Llegaste tarde: alguien fue más rápido. 😔", ephemeral=True)
        await interaction.response.send_message(f"🎁 ¡Es tuyo! Te llevas **{Doc['prize']}**.", ephemeral=True)
        if D.Full(Won):
            await self.Close(Won)

    async def Join(self, interaction: discord.Interaction, drop_id: str):
        Doc = await Db()[D.DROPS].find_one_and_update({"_id": drop_id, "status": "live", "entries": {"$ne": interaction.user.id}},
                                                      {"$push": {"entries": interaction.user.id}}, return_document=True)
        if not Doc:
            Old = await Db()[D.DROPS].find_one({"_id": drop_id})
            Text = "Ya estás dentro. ¡Suerte!" if Old and Old["status"] == "live" else "Este drop ya se cerró."
            return await interaction.response.send_message(Text, ephemeral=True)
        await interaction.response.send_message("🎟️ ¡Dentro! Cuando acabe el tiempo elijo al azar.", ephemeral=True)
        await self.Redraw(Doc)

    async def Close(self, drop: dict, by: int | None = None):
        """Ends a live drop: the draw (sorteo), the prizes and the result."""
        Doc = await Db()[D.DROPS].find_one_and_update({"_id": drop["_id"], "status": "live"},
                                                      {"$set": {"status": "ended", "ended_at": D.Now(), "ended_by": by}}, return_document=True)
        if not Doc:
            return
        self.words.pop(Doc["channel_id"], None)
        if Doc["mode"] == "sorteo":
            Doc["winners"] = D.Pick(Doc.get("entries") or [], int(Doc["winners_count"]))
            await Db()[D.DROPS].update_one({"_id": Doc["_id"]}, {"$set": {"winners": Doc["winners"]}})
        Guild = self.client.get_guild(Doc["guild_id"])
        Given = await self.Give(Guild, Doc) if Guild else []
        await Db()[D.DROPS].update_one({"_id": Doc["_id"]}, {"$set": {"given": Given}})
        await self.Redraw(Doc)
        Ref = Doc.get("signal")
        if Ref:
            Winners = Doc["winners"]
            Text = (f"🎁 {' '.join(f'<@{U}>' for U in Winners)} {'se lleva' if len(Winners) == 1 else 'se llevan'} **{Doc['prize']}**."
                    + ("" if D.AutoText(Doc) else "\n-# Reclama tu premio por ticket.") if Winners else f"Nadie se llevó **{Doc['prize']}** esta vez.")
            try:
                await Send(self.client.http, Ref["channel"], [{"type": 10, "content": Text}],
                           {"parse": [], "users": [str(U) for U in Winners]}, reply_to=Ref["id"])
            except discord.HTTPException:
                pass

    async def Give(self, guild: discord.Guild, drop: dict) -> list[str]:
        """Coins and the role for each winner; what went wrong is kept so the staff see it on the website."""
        Notes = []
        for U in drop.get("winners") or []:
            if int(drop.get("coins") or 0):
                try:
                    from core.economy.constants import CREATED
                    from core.economy.service import Economy

                    await Economy().Add(guild.id, U, int(drop["coins"]), f"Drop: {drop['prize'][:60]}", kind=CREATED, ref=f"drop:{drop['_id']}")
                except Exception as e:
                    Notes.append(f"<@{U}>: monedas sin pagar ({e})")
            if drop.get("role"):
                Member, Role = guild.get_member(U), guild.get_role(drop["role"])
                try:
                    if Member and Role:
                        await Member.add_roles(Role, reason=f"Drop: {drop['prize'][:60]}")
                    else:
                        Notes.append(f"<@{U}>: rol sin dar")
                except discord.HTTPException:
                    Notes.append(f"<@{U}>: no pude dar el rol")
        return Notes

    async def Cancel(self, guild: discord.Guild, drop_id: str, by: int) -> str:
        Doc = await Db()[D.DROPS].find_one_and_update({"_id": drop_id, "guild_id": guild.id, "status": {"$in": ["scheduled", "live"]}},
                                                      {"$set": {"status": "cancelled", "ended_at": D.Now(), "ended_by": by}}, return_document=True)
        if not Doc:
            return ""
        self.words.pop(Doc["channel_id"], None)
        await self.Redraw(Doc)
        if Doc.get("announce"):
            try:
                await Edit(self.client.http, Doc["announce"]["channel"], Doc["announce"]["id"],
                           [{"type": 17, "accent_color": D.COLOR, "components": [{"type": 10, "content": f"## ~~🎁 {Doc['prize']}~~\nEste drop se canceló."}]}])
            except discord.HTTPException:
                pass
        return "Drop cancelado."

    # ---------- the clock ----------

    @tasks.loop(seconds=5)
    async def Loop(self):
        try:
            Docs = await Db()[D.DROPS].find({"status": {"$in": ["scheduled", "live"]}}).to_list(length=100)
        except Exception as e:
            return logger.warning(f"[Drops] Loop failed: {e!r}")
        Now = D.Now()
        self.words = {Doc["channel_id"]: Doc["_id"] for Doc in Docs if Doc["status"] == "live" and Doc["mode"] == "palabra"}
        for Doc in Docs:
            try:
                What = D.Due(Doc, Now)
                if What == "start":
                    await self.Start(Doc)
                elif What == "close":
                    await self.Close(Doc)
            except Exception:
                logger.exception(f"[Drops] {Doc['_id']} failed")

    @Loop.before_loop
    async def BeforeLoop(self):
        await self.client.wait_until_ready()


async def setup(client: commands.Bot) -> None:
    await client.add_cog(Drops(client))
