"""The city on the website: the map with who lives where, and buying or leaving a plot. Same rules as Discord."""

from core.city import plan as P
from core.city import rules as R
from core.city.service import Name, Who
from core.city.sprites import Landmarks, SpriteFor


def Avatar(member) -> str | None:
    try:
        return str(member.display_avatar.replace(size=64).url)
    except Exception:
        return None


class WebCity:
    def __init__(self, city, guild, sections, eco_config, changed=None):
        """city: core.city.service.City; guild: () -> the guild; sections: async (guild_id) -> community config;
        eco_config: async () -> economy config; changed: (guild) -> None, to redraw the Discord picture soon."""
        self.city = city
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
        for Plot in P.Plots():
            Doc = Owners.get(Plot["id"])
            Owner = None
            if Doc:
                Uid = Doc["user_id"]
                if Uid not in People:
                    M = G.get_member(Uid)
                    People[Uid] = {"id": str(Uid), "name": M.display_name if M else "Alguien", "avatar": Avatar(M) if M else None}
                Owner = People[Uid]
            Plots.append({**Plot, "price": R.Price(S, Plot["barrio"]), "owner": Owner, "mine": bool(Doc and Doc["user_id"] == viewer.id),
                          "sprite": SpriteFor(Plot, bool(Doc))})
        Me = Who(viewer, Sections)
        Mine = [D for D in Owners.values() if D["user_id"] == viewer.id]
        Kinds = {P.BARRIOS[D["barrio"]]["kind"] for D in Mine}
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
            "barrios": {B: {"price": R.Price(S, B), "rent": R.Rent(S, B), "locked": R.WHY.get(R.Qualifies(B, Me, S) or "")}
                        for B in P.BARRIOS},
            "rules": {"active_messages": S["active_messages"], "rent_percent": S["rent_percent"], "grace_hours": S["grace_hours"],
                      "unpaid_weeks": S["unpaid_weeks"], "refund_percent": S["refund_percent"]},
            "me": {"id": str(viewer.id), "balance": Balance, "has_home": "home" in Kinds, "has_booster": "booster" in Kinds,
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
