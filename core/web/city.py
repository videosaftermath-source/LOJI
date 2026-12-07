"""The city on the website: the map with who lives where, and buying or leaving a plot. Same rules as Discord."""

from core.city import plan as P
from core.city import rules as R
from core.city.service import Name, Who
from core.city.sprites import Landmarks, SpriteFor
from core.city import furniture as F
from core.city import home as HM
from core.city import wardrobe as WD


def Avatar(member) -> str | None:
    try:
        return str(member.display_avatar.replace(size=64).url)
    except Exception:
        return None


class WebCity:
    def __init__(self, city, guild, sections, eco_config, changed=None, homes=None, pictures=None, wardrobe=None):
        """city: core.city.service.City; guild: () -> the guild; sections: async (guild_id) -> community config;
        eco_config: async () -> economy config; changed: (guild) -> None, to redraw the Discord picture soon;
        homes: core.city.home.Homes; pictures: keeps the Cuadros' images in Discord (Pictures in cogs/Modules/web.py)."""
        self.city = city
        self.homes = homes
        self.pictures = pictures
        self.wardrobe = wardrobe  # core.city.wardrobe.Wardrobe: the avatars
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
                      "unpaid_weeks": S["unpaid_weeks"], "refund_percent": S["refund_percent"]},
            "me": {"id": str(viewer.id), "balance": Balance, "has_home": Kinds.count("home") >= R.Limit("home", Me),
                   "has_booster": "booster" in Kinds, "has_flat": "apartment" in Kinds,
                   "plots": [{"id": D["plot"], "name": Name(P.Plot(D["plot"])), "refund": R.Refund(S, D.get("price", 0)),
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
        """The member's house, for their profile."""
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
        Out = {**H, "owner": await self.Person(H["owner"]), "mine": Mine,
               "room": {"name": Room["name"], "w": Room["w"], "d": Room["d"],
                        "windows": {k: sorted(v) for k, v in F.WindowTiles(H["kind"]).items()}},
               "upgrade": None, "currency": (await self.eco_config())["currency"],
               "pieces": {C["id"]: {"name": C["name"], "kind": C["kind"], "w": C["w"], "d": C["d"]} for C in HM.Catalog()},
               "looks": {str(K): V for K, V in (await self.wardrobe.Looks(G, [H["owner"]])).items()} if self.wardrobe and H["owner"] else {}}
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
        return Out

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
        raise R.CityError("No encontrado", 404)

    # ---------------- the avatar ----------------
    def Wardrobe(self):
        if not self.wardrobe:
            raise R.CityError("Los avatares no están disponibles.", 503)
        return self.wardrobe

    async def Booster(self, member) -> bool:
        Sections, _ = await self.Settings(member.guild.id)
        return bool(Who(member, Sections)["booster"])

    async def Avatar(self, viewer) -> dict:
        G = viewer.guild.id
        Booster = await self.Booster(viewer)
        Doc = await self.Wardrobe().Get(G, viewer.id, Booster)
        return {**WD.Public(Doc), "booster": Booster, "catalog": WD.Catalog(), "options": WD.Options(),
                "balance": await self.city.eco.Balance(G, viewer.id), "currency": (await self.eco_config())["currency"]}

    async def AvatarAction(self, member, action: str, body: dict) -> dict:
        G, U = member.guild.id, member.id
        Booster = await self.Booster(member)
        if action == "look":
            return await self.Wardrobe().SetLook(G, U, body, Booster)
        if action == "buy":
            return await self.Wardrobe().Buy(G, U, str(body.get("item") or ""), Booster)
        raise R.CityError("No encontrado", 404)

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
