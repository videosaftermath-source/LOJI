"""The city on the website: the map with who lives where, and buying or leaving a plot. Same rules as Discord."""

from core.city import plan as P
from core.city import rules as R
from core.city.service import Name, Who
from core.city.sprites import Landmarks, SpriteFor
from core.city import furniture as F
from core.city import home as HM
from core.city import wardrobe as WD
from core.city import visits as VS
from core.city import mini as MN


def Avatar(member) -> str | None:
    try:
        return str(member.display_avatar.replace(size=64).url)
    except Exception:
        return None


class WebCity:
    def __init__(self, city, guild, sections, eco_config, changed=None, homes=None, pictures=None, wardrobe=None,
                 visits=None, titles=None):
        """city: core.city.service.City; guild: () -> the guild; sections: async (guild_id) -> community config;
        eco_config: async () -> economy config; changed: (guild) -> None, to redraw the Discord picture soon;
        homes: core.city.home.Homes; pictures: keeps the Cuadros' images in Discord (Pictures in cogs/Modules/web.py)."""
        self.city = city
        self.homes = homes
        self.pictures = pictures
        self.wardrobe = wardrobe  # core.city.wardrobe.Wardrobe: the avatars
        self.visits = visits  # core.city.visits.Visits: who is in each house, and the record players
        self.titles = titles or YoutubeTitles  # async (ids) -> {id: title}
        self.medals = None  # core.medals.Medals: counts the days you walk into the Plaza
        self.medal_page = None  # core.web.medals.WebMedals: what a "Vitrina de medallas" shows
        self.companions = None  # core.city.companions.Companions: the pets that walk with you
        self.guild = guild
        self.sections = sections
        self.eco_config = eco_config
        self.changed = changed

    async def Settings(self, guild_id: int) -> tuple[dict, dict]:
        Sections = await self.sections(guild_id)
        return Sections, R.Merge(Sections.get("city"))

    async def Map(self, viewer) -> dict:
        G = viewer.guild
        Sections, S = await self.Settings(G.id)
        Owners = {D["plot"]: D for D in await self.city.Owned(G.id)}
        People = {}
        Plots = []

        def OwnerOf(Doc):
            if not Doc:
                return None
            Uid = Doc["user_id"]
            if Uid not in People:
                M = G.get_member(Uid)
                People[Uid] = {"id": str(Uid), "name": M.display_name if M else "Alguien", "avatar": Avatar(M) if M else None}
            return People[Uid]

        for Plot in P.Plots():
            Doc = Owners.get(Plot["id"])
            Owner = OwnerOf(Doc)
            Plots.append({**Plot, "price": R.Price(S, Plot["barrio"]), "owner": Owner, "mine": bool(Doc and Doc["user_id"] == viewer.id),
                          "sprite": SpriteFor(Plot, bool(Doc))})
        Units = []
        for Unit in P.Units():
            Doc = Owners.get(Unit["id"])
            Units.append({**Unit, "name": Name(Unit), "price": R.Price(S, Unit["barrio"]), "owner": OwnerOf(Doc),
                          "mine": bool(Doc and Doc["user_id"] == viewer.id)})
        Me = Who(viewer, Sections)
        Mine = [D for D in Owners.values() if D["user_id"] == viewer.id]
        Kinds = [P.BARRIOS[D["barrio"]]["kind"] for D in Mine]
        Config = await self.eco_config()
        Balance = await self.city.eco.Balance(G.id, viewer.id)
        Week = {}  # plot -> messages so far in its rent week
        for D in Mine:
            if D.get("rent_due"):
                Week[D["plot"]] = await self.city.Messages(G.id, viewer.id, R.Aware(D["rent_due"]) - R.WEEK, R.Now())
        return {
            "enabled": bool(S["enabled"]),
            "layout": {**P.Layout(), "sprites": Landmarks()},
            "plots": Plots,
            "units": Units,
            "barrios": {B: {"price": R.Price(S, B), "rent": R.Rent(S, B), "locked": R.WHY.get(R.Qualifies(B, Me, S) or "")}
                        for B in P.BARRIOS},
            "rules": {"active_messages": S["active_messages"], "rent_percent": S["rent_percent"], "grace_hours": S["grace_hours"],
                      "unpaid_weeks": S["unpaid_weeks"], "sell_percent": R.SELL_PERCENT, "sell_tax": R.SELL_TAX},
            "me": {"id": str(viewer.id), "balance": Balance, "has_home": Kinds.count("home") >= R.Limit("home", Me),
                   "has_booster": "booster" in Kinds, "has_flat": "apartment" in Kinds,
                   "special": [{"id": H, "name": HM.SPECIAL[H]} for H in HM.Special(S, viewer.id)],
                   "plots": [{"id": D["plot"], "name": Name(P.Plot(D["plot"])), "refund": R.Refund(S, HM.Paid(S, D)),
                              "rent_due": R.Aware(D["rent_due"]).isoformat() if D.get("rent_due") else None,
                              "unpaid": int(D.get("unpaid") or 0), "messages": Week.get(D["plot"], 0),
                              "lost_at": R.Aware(D["lost_at"]).isoformat() if D.get("lost_at") else None}
                             for D in Mine if P.Plot(D["plot"])]},
            "currency": Config["currency"],
        }

    async def Buy(self, member, body: dict) -> dict:
        Sections, S = await self.Settings(member.guild.id)
        Out = await self.city.Buy(member, str(body.get("plot") or ""), Who(member, Sections), S)
        if self.changed:
            self.changed(member.guild)
        return {"plot": Out["plot"]["id"], "name": Name(Out["plot"]), "price": Out["price"], "balance": Out["balance"]}

    async def Leave(self, member, body: dict) -> dict:
        _, S = await self.Settings(member.guild.id)
        Out = await self.city.Leave(member, str(body.get("plot") or ""), S)
        if self.changed:
            self.changed(member.guild)
        return Out

    async def House(self, guild_id: int, user_id: int) -> dict | None:
        """The member's house, for their profile: the palace or a Council house first, then their plot."""
        _, S = await self.Settings(guild_id)
        for H in HM.Special(S, user_id):
            return {"id": H, "name": HM.SPECIAL[H], "barrio": None, "barrio_name": "Ciudad del Sótano", "special": True}
        for D in await self.city.Mine(guild_id, user_id):
            Plot = P.Plot(D["plot"])
            if Plot and P.BARRIOS[Plot["barrio"]]["kind"] == "home":
                return {"id": Plot["id"], "name": Name(Plot), "barrio": Plot["barrio"], "barrio_name": P.BARRIOS[Plot["barrio"]]["name"]}
        return None

    # ---------------- inside the houses ----------------
    def Homes(self):
        if not self.homes:
            raise R.CityError("Las casas por dentro no están disponibles.", 503)
        return self.homes

    async def Person(self, user_id):
        M = self.guild().get_member(int(user_id)) if user_id and self.guild() else None
        return {"id": str(user_id), "name": M.display_name if M else "Alguien", "avatar": Avatar(M) if M else None} if user_id else None

    async def Home(self, viewer, home: str) -> dict:
        G = viewer.guild.id
        _, S = await self.Settings(G)
        H = await self.Homes().Open(G, home, S)
        Room = F.ROOMS[H["kind"]]
        Mine = H["owner"] == viewer.id
        Owner = H["owner"]
        Visitors, House = [], {"privacy": "abierta", "playlist": []}
        if self.visits:
            await self.visits.Enter(G, home, Owner, viewer.id)
            if not Mine:
                await self.visits.Here(G, home, viewer.id)
            House = await self.visits.House(G, home, Owner)
            Visitors = [U for U in await self.visits.Visitors(G, home) if U != Owner]
        Out = {**H, "owner": await self.Person(H["owner"]), "mine": Mine,
               "room": {"name": Room["name"], "w": Room["w"], "d": Room["d"],
                        "windows": {k: sorted(v) for k, v in F.WindowTiles(H["kind"]).items()}},
               "upgrade": None, "currency": (await self.eco_config())["currency"],
               "pieces": {C["id"]: {"name": C["name"], "kind": C["kind"], "w": C["w"], "d": C["d"]} for C in HM.Catalog()},
               "looks": await self.Looks(G, [Owner, *Visitors]),
               "visitors": [await self.Person(U) for U in Visitors], "privacy": House["privacy"],
               "privacies": VS.PRIVACY, "jukebox": any(I["item"] == "tocadiscos" for I in H["items"]),
               "playlist": House["playlist"], "pets": await self.PetsOf(G, [Owner, *Visitors])}
        if any(I["item"] == "vitrina-medallas" for I in H["items"]):
            Out["vitrina"] = await self.Vitrina(Owner)
        if H["barrio"]:
            Price = HM.UpgradePrice(S, H["barrio"], H["level"])
            if Price is not None:
                Out["upgrade"] = {"level": H["level"] + 1, "price": Price, "name": F.ROOMS[F.LEVELS[H["level"]]]["name"]}
        if Mine:
            Out["catalog"] = HM.Catalog()
            for C in Out["catalog"]:
                C["price"] = int((S.get("furniture") or {}).get(C["id"], C["price"]))
            Out["storage"] = await self.Homes().Storage(G, viewer.id)
            Out["balance"] = await self.city.eco.Balance(G, viewer.id)
            Out["friends"] = [str(F) for F in await self.visits.Friends(G, viewer.id)] if self.visits else []
        return Out

    async def Vitrina(self, owner) -> list:
        """The owner's featured medals, for a "Vitrina de medallas" in their house."""
        M = self.guild().get_member(int(owner)) if self.medal_page and self.guild() else None
        if not M:
            return []
        try:
            P = await self.medal_page.Page(M)
        except Exception:
            return []
        ById = {m["id"]: m for m in P["list"] if m["tier"]} | {s["id"]: s for s in P["staff"]}
        return [ById[I] for I in P["featured"] if I in ById]

    async def Looks(self, guild_id: int, ids) -> dict:
        Ids = [U for U in ids if U]
        return {str(K): V for K, V in (await self.wardrobe.Looks(guild_id, Ids)).items()} if self.wardrobe and Ids else {}

    def Visits(self):
        if not self.visits:
            raise R.CityError("Las visitas no están disponibles.", 503)
        return self.visits

    async def Visit(self, member, home: str, action: str, body: dict) -> dict:
        """here: I'm still in this house (and who else is); leave; and, for whoever lives there: kick, privacy, friend,
        playlist."""
        G, U = member.guild.id, member.id
        _, S = await self.Settings(G)
        V = self.Visits()
        Owner, _ = await self.Homes().Owner(G, home, S)
        if action in ("here", "leave"):
            if action == "leave":
                await V.Leave(G, home, U)
                return {"ok": True}
            await V.Enter(G, home, Owner, U)
            if U != Owner:
                await V.Here(G, home, U)
            Visitors = [I for I in await V.Visitors(G, home) if I != Owner]
            House = await V.House(G, home, Owner)
            return {"visitors": [await self.Person(I) for I in Visitors], "looks": await self.Looks(G, [Owner, *Visitors]),
                    "privacy": House["privacy"], "playlist": House["playlist"]}
        if Owner != U:
            raise R.CityError("Solo quien vive aquí puede hacer eso.", 403)
        if action == "privacy":
            return await V.SetPrivacy(G, home, U, str(body.get("privacy") or ""))
        if action == "playlist":
            return await V.SetPlaylist(G, home, U, body.get("links"), self.titles)
        Who_ = int(str(body.get("user") or "0")) if str(body.get("user") or "").isdigit() else 0
        if not Who_:
            raise R.CityError("¿A quién?", 400)
        if action == "kick":
            return await V.Kick(G, home, U, Who_)
        if action == "friend":
            return await V.SetFriend(G, U, Who_, bool(body.get("on")))
        raise R.CityError("No encontrado", 404)

    async def HomeAction(self, member, home: str, action: str, body: dict) -> dict:
        G, U = member.guild.id, member.id
        _, S = await self.Settings(G)
        H = self.Homes()
        if action == "upgrade":
            return await H.Upgrade(G, U, home, S)
        if action == "buy":
            await H.Editable(G, U, home, S)
            return await H.Buy(G, U, str(body.get("item") or ""), S)
        if action == "place":
            return await H.Place(G, U, str(body.get("id") or ""), home, body.get("x"), body.get("y"), body.get("rot"), S)
        if action == "store":
            return await H.Store(G, U, str(body.get("id") or ""))
        if action == "sell":
            Out = await H.Sell(G, U, str(body.get("id") or ""))
            Image = Out.pop("image", None)
            if Image and self.pictures:
                try:
                    await self.pictures.Delete(Image["channel"], Image["message"])
                except Exception:
                    pass
            return Out
        raise R.CityError("No encontrado", 404)

    # ---------------- the avatar ----------------
    def Wardrobe(self):
        if not self.wardrobe:
            raise R.CityError("Los avatares no están disponibles.", 503)
        return self.wardrobe

    # ---------------- companions (core/city/companions.py) ----------------
    async def PetStatus(self, member) -> tuple[bool, bool]:
        """(booster, vip): what the booster-only and VIP-only pets ask for."""
        Sections, _ = await self.Settings(member.guild.id)
        W = Who(member, Sections)
        return bool(W["booster"]), bool(W["vip"])

    def Companions(self):
        if not self.companions:
            raise R.CityError("Las mascotas no están disponibles.", 503)
        return self.companions

    async def Pets(self, viewer) -> dict:
        G, U = viewer.guild.id, viewer.id
        B, V = await self.PetStatus(viewer)
        return {**self.Companions().Public(await self.Companions().Get(G, U), B, V), "booster": B, "vip": V,
                "balance": await self.city.eco.Balance(G, U), "currency": (await self.eco_config())["currency"]}

    async def PetAction(self, viewer, action: str, data: dict) -> dict:
        G, U = viewer.guild.id, viewer.id
        B, V = await self.PetStatus(viewer)
        Pet = data.get("pet")
        if action == "buy":
            Out = await self.Companions().Buy(G, U, str(Pet or ""), B, V)
        elif action == "use":
            Out = {"active": await self.Companions().Use(G, U, str(Pet) if Pet else None, B, V)}
        else:
            raise R.CityError("No encontrado", 404)
        return {**Out, **(await self.Pets(viewer))}

    async def PetsOf(self, guild_id: int, ids) -> dict:
        """{user id (str): pet} for the people in a house."""
        if not self.companions or not self.guild():
            return {}
        People = {}
        for U in ids:
            M = self.guild().get_member(int(U)) if U else None
            if M:
                People[M.id] = await self.PetStatus(M)
        return {str(K): V for K, V in (await self.companions.Outs(guild_id, People)).items()}

    async def Booster(self, member) -> bool:
        Sections, _ = await self.Settings(member.guild.id)
        return bool(Who(member, Sections)["booster"])

    async def Avatar(self, viewer) -> dict:
        G = viewer.guild.id
        Booster = await self.Booster(viewer)
        Doc = await self.Wardrobe().Get(G, viewer.id, Booster)
        return {**WD.Public(Doc), "booster": Booster, "catalog": WD.Catalog(viewer.id), "options": WD.Options(viewer.id),
                "balance": await self.city.eco.Balance(G, viewer.id), "currency": (await self.eco_config())["currency"]}

    async def AvatarAction(self, member, action: str, body: dict) -> dict:
        G, U = member.guild.id, member.id
        Booster = await self.Booster(member)
        if action == "look":
            return await self.Wardrobe().SetLook(G, U, body, Booster)
        if action == "buy":
            return await self.Wardrobe().Buy(G, U, str(body.get("item") or ""), Booster)
        if action == "sell":
            return await self.Wardrobe().Sell(G, U, str(body.get("item") or ""))
        if action == "profile":
            return {"shown": await self.Wardrobe().SetShown(G, U, bool(body.get("show")))}
        raise R.CityError("No encontrado", 404)

    async def Figure(self, member, mine: bool) -> dict | None:
        """The avatar and pet for someone's profile page. Hidden ones only reach their owner (to show them again)."""
        if not self.wardrobe:
            return None
        G, U = member.guild.id, member.id
        Doc = await self.wardrobe.col.find_one({"_id": self.wardrobe.Key(G, U)})
        if not Doc:
            return None
        Shown = Doc.get("profile") is not False
        if not Shown and not mine:
            return None
        Booster, Vip = await self.PetStatus(member)
        Look = Doc["look"] if Booster else self.wardrobe.Basics(Doc)
        Pet = await self.companions.Out(G, U, Booster, Vip) if self.companions else None
        return {"look": Look, "pet": Pet, "shown": Shown}

    # ---------------- the Plaza ----------------
    async def PlazaMe(self, viewer) -> dict:
        """Who walks into the Plaza: the live room (a Durable Object in the website's Worker) asks this when you connect."""
        G = viewer.guild.id
        Doc = await self.Wardrobe().Get(G, viewer.id, await self.Booster(viewer))
        if self.medals:
            try:
                from core.economy.activity import LocalDay

                Offset = ((await self.eco_config()).get("activity") or {}).get("utc_offset", -5)
                await self.medals.Walked(G, viewer.id, LocalDay(R.Now(), Offset).isoformat())
            except Exception:
                pass
        Pet = None
        if self.companions:
            Pet = await self.companions.Out(G, viewer.id, *(await self.PetStatus(viewer)))
        return {"id": str(viewer.id), "name": viewer.display_name, "avatar": Avatar(viewer), "v": MN.Version(Doc["look"]), "pet": Pet}

    async def Mini(self, viewer, user_id: str) -> bytes:
        """Someone's mini avatar sheet (core/city/mini.py)."""
        if not str(user_id).isdigit() or len(str(user_id)) > 20:
            raise R.CityError("No encontrado", 404)
        U = int(user_id)
        Look = (await self.Wardrobe().Looks(viewer.guild.id, [U])).get(U)
        if not Look:
            M = self.guild().get_member(U) if self.guild() else None
            if not M:
                raise R.CityError("No encontrado", 404)
            Look = (await self.Wardrobe().Get(viewer.guild.id, U, await self.Booster(M)))["look"]
        return MN.Png(Look)

    async def SetPicture(self, member, item_id: str, data: bytes, content_type: str) -> dict:
        G = member.guild.id
        _, S = await self.Settings(G)
        Doc = await self.Homes().Mine(G, member.id, item_id)
        if Doc["item"] != "cuadro":
            raise R.CityError("Solo los cuadros llevan imagen.", 400)
        if not self.pictures:
            raise R.CityError("Los cuadros no están disponibles.", 503)
        Channel, Message = await self.pictures.Upload(G, member, data, content_type, S)
        Old = await self.Homes().SetPicture(G, member.id, item_id, Channel, Message)
        if Old:
            await self.pictures.Delete(Old["channel"], Old["message"])
        return {"ok": True}

    async def PictureUrl(self, member, item_id: str) -> str:
        Image = await self.Homes().Picture(member.guild.id, item_id)
        Url = await self.pictures.Url(Image["channel"], Image["message"]) if Image and self.pictures else None
        if not Url:
            raise R.CityError("Este cuadro no tiene imagen.", 404)
        return Url


async def YoutubeTitles(ids) -> dict:
    """The songs' names, from YouTube's oEmbed (no key needed). Whatever fails keeps a generic name."""
    import asyncio
    import aiohttp

    Out = {}
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=6)) as S:
            async def One(I):
                try:
                    async with S.get("https://www.youtube.com/oembed", params={"url": f"https://www.youtube.com/watch?v={I}", "format": "json"}) as r:
                        if r.status == 200:
                            Out[I] = str((await r.json()).get("title") or "")[:120] or None
                except Exception:
                    pass
            await asyncio.gather(*(One(I) for I in ids))
    except Exception:
        pass
    return {K: V for K, V in Out.items() if V}
