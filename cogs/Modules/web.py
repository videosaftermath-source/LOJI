"""
Starts LOJI's website API (core/web) inside the bot, plus the Cloudflare Tunnel if configured.
Nothing happens until WEB_SECRET is in .env. See docs/web.md.
"""

import asyncio
import logging

import discord
from discord.ext import commands

from core.web import settings as WS

logger = logging.getLogger(__name__)


class Web(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
        self.server = None
        self.tasks: list[asyncio.Task] = []
        self.tunnel = None

    async def cog_load(self):
        try:
            Settings = WS.Load()
        except ValueError as e:
            logger.error(f"[Web] {e}. The website stays off.")
            return
        if not Settings:
            return
        import uvicorn

        from core.community import Store
        from core.web.app import Backend, CreateApp
        from core.web.oauth import DiscordOAuth

        Bot = self.client
        Db = Bot.db

        def Guild():
            return Bot.get_guild(Settings.guild_id)

        async def Member(user_id: int):
            G = Guild()
            if not G:
                return None
            M = G.get_member(user_id)
            if M:
                return M
            try:
                return await G.fetch_member(user_id)
            except (discord.NotFound, discord.HTTPException):
                return None

        async def Config():
            return await Db["Config"].find_one({"_id": Settings.guild_id})

        async def Levels():
            return (await Store().Get(Settings.guild_id))["levels"]

        async def Badges(member):
            from cogs.Modules.Growth import cards
            from core import levels as L

            Era = await Db[L.TATSU].find_one({"_id": cards.Key(member.guild.id, member.id)})
            return [{"name": N, "color": C} for N, C in await cards.Badges(member, Era)]

        async def Banner(member):
            from cogs.Modules.Growth import cards
            from core.web.images import Jpeg

            Card = await Db[cards.CARDS].find_one({"_id": cards.Key(member.guild.id, member.id)})
            return await asyncio.to_thread(Jpeg, await cards.Background(member, Card))

        from core.economy.config import EcoConfig
        from core.economy.registry import Eco
        from core.web.casino import WebCasino

        async def EconomyConfig():
            return await EcoConfig().Get(Settings.guild_id)

        def Played(user_id: int):
            Bot.dispatch("economy_progress", Settings.guild_id, user_id, "play", 1)

        Casino = WebCasino(Db, Eco(), EconomyConfig, Played)
        await Casino.Setup()
        self.casino = Casino

        from core.web.gacha import WebGacha

        def Pulled(user_id: int, count: int):
            Bot.dispatch("economy_progress", Settings.guild_id, user_id, "gacha", count)

        Gacha = WebGacha(Db, Eco(), EconomyConfig, Pulled)

        from core.web.staff import WebStaff

        Staff = WebStaff(Db, Guild, Member, Config, Bot.dispatch)

        from core.web.vip import WebVip

        Vip = WebVip(Db, Guild, EconomyConfig)

        from core.city.home import Homes
        from core.city.pictures import Pictures
        from core.city.service import Service as CityService
        from core.city.visits import Visits
        from core.city.wardrobe import Wardrobe
        from core.web.city import WebCity
        from core.city.chat import Chat as PlazaChat
        from core.city.fishing import Fishing
        from core.city.cart import Cart
        from core.city.ramen import Ramen
        from core.city.sacks import Sacks
        from core.city.tea import TeaHouse

        CityHomes = Homes(Db, CityService().eco)
        await CityHomes.Setup()
        CityWardrobe = Wardrobe(Db, CityService().eco)
        await CityWardrobe.Setup()
        CityVisits = Visits(Db)
        await CityVisits.Setup()
        City = WebCity(CityService(), Guild, Store().Get, EconomyConfig, homes=CityHomes, pictures=Pictures(Bot, Guild),
                       wardrobe=CityWardrobe, visits=CityVisits)

        from cogs.Modules.Growth import medals as MG
        from core.web.medals import WebMedals

        Medals = WebMedals(MG.Service(), Levels, MG.IsBooster, MG.StaffMedals)
        City.medals = MG.Service()
        City.medal_page = Medals
        from core.city.companions import Companions

        City.companions = Companions(Db, CityService().eco)
        await City.companions.Setup()

        from cogs.Modules.Growth import cards as CardsCog
        from core.web.card import WebCard
        from core.web.pets import WebPets

        async def SubmitBanner(member, data: bytes) -> str:
            Cog = Bot.get_cog("ProfileCards")
            if not Cog:
                return "Ahora mismo no puedo enviarlo al staff. Prueba en un rato."
            return await Cog.Submit(member, data)

        Card = WebCard(Db, CardsCog.CleanBio, CardsCog.CanCustom, SubmitBanner, "el tag del servidor, boosters y los tiers VIP")

        from core import profile_extras as PX

        async def Preview(member, changes):
            return (await CardsCog.ProfileImage(member, changes))[0]

        from types import SimpleNamespace

        from cogs.Modules.Growth import events as EV
        from core.web.fun import WebFun

        def Cog(name):
            from core.web.fun import FunError

            Found = Bot.get_cog(name)
            if not Found:
                raise FunError(503, "Esa parte del bot no está cargada ahora mismo.")
            return Found

        async def GiveawaySettings():
            return (await Store().Get(Settings.guild_id))["giveaways"]

        async def DmComponents(guild, member, components):
            from cogs.Modules.Community.community import SendJson

            try:
                Dm = await member.create_dm()
                await SendJson(Bot.http, Dm.id, components)
                return ""
            except discord.Forbidden:
                return "No puedo escribirte por MD: abre los mensajes directos del servidor."
            except discord.HTTPException as e:
                return f"Discord no acepta el diseño: {e.text or e}"

        from cogs.Modules.Growth import anime as AN

        async def AnimeSettings():
            return (await Store().Get(Settings.guild_id))["anime"]

        async def EventSettings():
            return (await Store().Get(Settings.guild_id))["events"]

        async def Offset():
            return int((await EconomyConfig())["activity"].get("utc_offset", 0) or 0)

        Fun = WebFun(Db, Guild, EventSettings, Offset, SimpleNamespace(
            publish=lambda G, E: EV.Publish(Bot, G, E),
            preview=lambda G, E, M: EV.SendPreview(Bot, G, E, M),
            components=EV.Components,
            finish=lambda G, E, W, M, S: EV.Finish(Bot, G, E, W, M, S),
            cancel=lambda G, E, M, S: EV.Cancelled(Bot, G, E, M, S),
            dm=DmComponents,
            gw_post=lambda G, M, Dr: Cog("Giveaways").Post(G, M, Dr),
            gw_end=lambda Id, By: Cog("Giveaways").End(Id, By),
            gw_reroll=lambda G, Id, N: Cog("Giveaways").Reroll(G, Id, N),
            gw_cancel=lambda G, Id, By: Cog("Giveaways").Cancel(G, Id, By),
            drop_create=lambda G, M, Dr, C, A, P, J: Cog("Drops").Create(G, M, Dr, C, A, P, J),
            drop_cancel=lambda G, Id, By: Cog("Drops").Cancel(G, Id, By),
            drop_close=lambda Doc, By: Cog("Drops").Close(Doc, By),
            anime_refresh=AN.RefreshSchedule, anime_publish=AN.PublishSchedule, anime_image=AN.SchedulePng,
        ), prize_settings=GiveawaySettings, anime_settings=AnimeSettings,
            anime_save=lambda Changes: Store().Set(Settings.guild_id, "anime", Changes))

        from core.web.xmas import WebXmas

        async def Dm(member, text):
            await member.send(text, allowed_mentions=discord.AllowedMentions.none())

        Xmas = WebXmas(Db, Guild, Eco().economy, Offset, dm=Dm, url=Settings.public_url)
        await Xmas.Setup()
        self.xmas = Xmas
        self.tasks.append(asyncio.create_task(self.XmasMorning()))

        App = CreateApp(
            Settings, Db, Backend(Guild, Member, Config, Levels, Badges, Banner, Casino, Gacha, Staff, Vip, City,
                    plaza=PlazaChat(Db, Bot), fishing=Fishing(Db, CityService().eco, EconomyConfig),
                    cart=Cart(Db, CityService().eco, EconomyConfig), ramen=Ramen(Db, CityService().eco, EconomyConfig), sacks=Sacks(Db, CityService().eco, EconomyConfig), tea=TeaHouse(Db, CityService().eco), medals=Medals, card=Card, pets=WebPets(Eco(), EconomyConfig),
                    preview=Preview, songs=PX.Songs(Db, Eco().economy), fun=Fun, xmas=Xmas),
            DiscordOAuth(Settings.client_id, Settings.client_secret, Settings.redirect_uri),
        )
        await App.state.sessions.Setup()
        Config_ = uvicorn.Config(App, host=Settings.host, port=Settings.port, log_level="warning", proxy_headers=False)
        self.server = uvicorn.Server(Config_)
        self.server.install_signal_handlers = lambda: None  # the bot owns the signals
        self.tasks.append(asyncio.create_task(self.server.serve()))
        logger.info(f"[Web] API listening on {Settings.host}:{Settings.port}")
        if Settings.tunnel_token:
            from core.web.tunnel import Tunnel

            self.tunnel = Tunnel(Settings.tunnel_token)
            self.tasks.append(asyncio.create_task(self.tunnel.Run()))

    async def XmasMorning(self):
        """On Christmas morning, a DM to everyone with gifts under their tree (once)."""
        while True:
            try:
                Told = await self.xmas.Morning()
                if Told:
                    logger.info(f"[Web] Told {Told} people about their Christmas gifts")
            except Exception:
                logger.exception("[Web] Christmas morning failed")
            await asyncio.sleep(600)

    async def cog_unload(self):
        if getattr(self, "casino", None):
            try:
                await self.casino.Close()
            except Exception:
                logger.exception("[Web] Could not close the casino games")
        if self.tunnel:
            await self.tunnel.Stop()
        if self.server:
            self.server.should_exit = True
        for T in self.tasks:
            try:
                await asyncio.wait_for(T, 15)
            except (asyncio.TimeoutError, asyncio.CancelledError, Exception):
                T.cancel()


async def setup(client: commands.Bot) -> None:
    await client.add_cog(Web(client))
