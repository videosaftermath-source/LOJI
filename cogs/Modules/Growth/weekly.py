"""
The weekly top (core/weekly.py): every minute LOJI checks whether the week is over; if it is, it gives the prizes
(shared role, role per position, coins, next week's multiplier), takes last week's roles away, posts the podium
image and starts a new week.
"""

import asyncio
import io
import logging
from datetime import timedelta

import discord
from discord.ext import commands, tasks

from core import rank_card as R
from core import weekly as W
from core.community import Store

logger = logging.getLogger(__name__)
LOJI_RED = discord.Color.from_rgb(150, 12, 18)
ASSETS = "weekly_assets"  # guild -> {"image": the uploaded podium background (1500x780 JPEG)}
MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def Db():
    from core.db import db

    return db


def Coins(n: int) -> str:
    return f"{int(n):,}".replace(",", ".")


def Day(dt) -> str:
    return f"{dt.day} {MONTHS[dt.month - 1]}"


def Subtitle(close, utc_offset: float, server: str) -> str:
    Local = W.Aware(close) + timedelta(hours=float(utc_offset))
    return f"Semana del {Day(Local - timedelta(days=6))} al {Day(Local)} · {server}"


async def Standings(guild: discord.Guild, week: str, limit: int) -> list[tuple[discord.Member, int]]:
    """The week's top, only people still in the server."""
    Docs = await Db()[W.WEEK].find({"guild_id": guild.id, "week": week}).sort("xp", -1).limit(limit + 20).to_list(length=limit + 20)
    Out = []
    for D in Docs:
        Member = guild.get_member(D["user_id"])
        if Member and not Member.bot:
            Out.append((Member, int(D["xp"])))
        if len(Out) >= limit:
            break
    return Out


async def PodiumFile(guild: discord.Guild, top: list[tuple[discord.Member, int]], s: dict, close, utc_offset: float, title: str = "TOP SEMANAL") -> discord.File:
    Levels = (await Store().Get(guild.id))["levels"]
    Name = Levels.get("display_name") or guild.name
    Entries = []
    for Member, Points in top[:3]:
        try:
            Avatar = await Member.display_avatar.replace(size=256, static_format="png").read()
        except (discord.HTTPException, ValueError):
            Avatar = None
        Entries.append((Avatar, Member.display_name, Points))
    Custom = await Db()[ASSETS].find_one({"_id": guild.id})
    if Custom and Custom.get("image"):
        from PIL import Image

        Background = Image.open(io.BytesIO(bytes(Custom["image"]))).convert("RGB")
    else:
        Background = R.BannerImage(s.get("banner") or "07_geometrico_seigaiha")
    Data = await asyncio.to_thread(R.DrawPodium, Background, Entries, title,
                                   Subtitle(close, utc_offset, Name))
    return discord.File(io.BytesIO(Data), filename="podio.webp")


def PrizeText(guild: discord.Guild, prize: dict) -> str:
    Parts = []
    Parts += [R_.mention for R_ in (guild.get_role(I) for I in W.PrizeRoles(prize)) if R_]
    if int(prize.get("coins") or 0):
        Parts.append(f"{Coins(prize['coins'])} monedas")
    if float(prize.get("x") or 1) > 1:
        Parts.append(f"x{float(prize['x']):g} en monedas esta semana")
    return " · ".join(Parts)


class WeeklyTop(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
        self.locks: dict[int, asyncio.Lock] = {}
        self.Loop.start()

    async def cog_load(self):
        try:
            await Db()[W.WEEK].create_index([("guild_id", 1), ("week", 1), ("user_id", 1)])
            await Db()[W.WEEK].create_index([("guild_id", 1), ("week", 1), ("xp", -1)])
        except Exception:
            pass

    def cog_unload(self):
        self.Loop.cancel()

    @tasks.loop(seconds=60)
    async def Loop(self):
        for Guild in self.client.guilds:
            try:
                Config = await Store().Get(Guild.id)
                S = Config["weekly"]
                W.Remember(Guild.id, S)
                if not S["enabled"]:
                    continue
                Offset = Config["levels"].get("utc_offset") or 0
                if not S.get("next_close"):
                    await Store().Set(Guild.id, "weekly", {"next_close": W.NextClose(W.Now(), S, Offset)})
                elif W.Now() >= W.Aware(S["next_close"]):
                    await self.Close(Guild)
            except Exception as e:
                logger.exception(f"[Weekly] Check failed in {Guild.id}: {e!r}")

    @Loop.before_loop
    async def BeforeLoop(self):
        await self.client.wait_until_ready()

    async def Close(self, guild: discord.Guild, by: int | None = None) -> str:
        """Ends the running week: prizes, roles, podium, and a new week."""
        async with self.locks.setdefault(guild.id, asyncio.Lock()):
            Config = await Store().Get(guild.id)
            S, Offset = Config["weekly"], Config["levels"].get("utc_offset") or 0
            Close = W.Aware(S.get("next_close")) or W.NextClose(W.Now(), S, Offset)
            if not by and W.Now() < Close:
                return "La semana todavía no ha terminado."
            Week = W.WeekId(Close)
            Top = await Standings(guild, Week, max(1, min(W.MAX_POSITIONS, int(S["positions"]))))
            Shared = guild.get_role(S.get("role") or 0)
            PrizeRoles = W.AllPrizeRoles(S)
            # Last week's winners give their roles back.
            for Id in S.get("winners") or []:
                Member = guild.get_member(Id)
                Gone = [R_ for R_ in (Member.roles if Member else []) if R_ == Shared or R_.id in PrizeRoles]
                if Gone:
                    try:
                        await Member.remove_roles(*Gone, reason="Top semanal: terminó su semana")
                    except discord.HTTPException:
                        pass
            Bonus, Lines = {}, []
            from core.bot.Module import ModuleCheck
            from core.economy.constants import CREATED, MODULE
            from core.economy.service import Economy

            Economy_ = await ModuleCheck(guild.id, MODULE)
            for Place, (Member, Points) in enumerate(Top, 1):
                Prize = W.Prize(S, Place)
                Roles = [R_ for R_ in (Shared, *(guild.get_role(I) for I in Prize["roles"])) if R_]
                if Roles:
                    try:
                        await Member.add_roles(*Roles, reason=f"Top semanal: puesto {Place}")
                    except discord.HTTPException as e:
                        logger.warning(f"[Weekly] Roles for {Member.id}: {e}")
                if Economy_ and int(Prize.get("coins") or 0) > 0:
                    try:
                        await Economy().Add(guild.id, Member.id, int(Prize["coins"]), f"Top semanal: puesto {Place}", kind=CREATED, ref="semanal")
                    except Exception as e:
                        logger.warning(f"[Weekly] Coins for {Member.id}: {e!r}")
                if float(Prize.get("x") or 1) > 1:
                    Bonus[str(Member.id)] = float(Prize["x"])
                Text = PrizeText(guild, Prize)
                Lines.append(f"`#{Place}` {Member.mention} · **{Coins(Points)}** puntos" + (f"\n-# {Text}" if Text else ""))
            New = W.NextClose(max(W.Now(), Close), S, Offset)
            await Store().Set(guild.id, "weekly", {"next_close": New, "last_week": Week, "winners": [M.id for M, _ in Top],
                                                   "bonus": Bonus, "bonus_until": New})
            W.Remember(guild.id, {**S, "bonus": Bonus, "bonus_until": New})
            # Only this week and the one that just ended are kept.
            await Db()[W.WEEK].delete_many({"guild_id": guild.id, "week": {"$nin": [Week, W.WeekId(New)]}})
            Channel = guild.get_channel(S.get("channel") or 0)
            if Channel and Top:
                embed = discord.Embed(title="Top semanal", color=LOJI_RED, description="\n".join(Lines))
                embed.set_image(url="attachment://podio.webp")
                embed.set_footer(text=f"Nueva semana en marcha · cierra el {W.DAYS[int(S['close_day'])]} a las {S['close_time']} · /top semanal")
                try:
                    await Channel.send(content=" ".join(M.mention for M, _ in Top), embed=embed,
                                       file=await PodiumFile(guild, Top, S, Close, Offset),
                                       allowed_mentions=discord.AllowedMentions(users=[M for M, _ in Top], roles=False, everyone=False))
                except discord.HTTPException as e:
                    logger.warning(f"[Weekly] Couldn't post in {guild.id}: {e}")
            elif Channel:
                try:
                    await Channel.send(embed=discord.Embed(color=LOJI_RED, description="Esta semana nadie ganó puntos chateando. Empieza una nueva: a ver quién se lo toma en serio."))
                except discord.HTTPException:
                    pass
            return f"Semana cerrada: {len(Top)} ganador{'es' if len(Top) != 1 else ''}. La próxima cierra {discord.utils.format_dt(New, 'R')}."


async def setup(client: commands.Bot) -> None:
    await client.add_cog(WeeklyTop(client))
