"""Medals (core/medals.py) on the website: every medal on the profile, and picking the featured ones."""

from core import medals as MD


class WebMedals:
    def __init__(self, service: MD.Medals, levels, booster, staff):
        """levels: async () -> the levels settings; booster: (member) -> bool;
        staff: async (member) -> the staff medal roles the member has (core.staff.medals.MedalRoles)."""
        self.service = service
        self.levels = levels
        self.booster = booster
        self.staff = staff

    async def Page(self, member) -> dict:
        from core.staff.medals import CleanName

        Result = await self.service.Check(member, await self.levels(), self.booster(member))
        Doc = Result["doc"] or {}
        Featured = Doc.get("featured") or []
        Staff = []
        for R in await self.staff(member):
            Icon = getattr(R, "display_icon", None)
            Staff.append({"id": f"staff:{R.id}", "name": CleanName(R.name), "icon": getattr(Icon, "url", None),
                          "emoji": Icon if isinstance(Icon, str) else None, "featured": f"staff:{R.id}" in Featured})
        return {"list": MD.Public(Doc, Result["progress"], self.booster(member)), "staff": Staff, "featured": Featured,
                "max": MD.FEATURED, "rewards": list(MD.REWARDS)}

    async def Feature(self, member, ids) -> dict:
        Staff = [R.id for R in await self.staff(member)]
        return {"featured": await self.service.SetFeatured(member, list(ids or [])[:20], Staff)}
