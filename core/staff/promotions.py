"""
Promoting staff: the rules shared by /promote and the website, so both pick the same next rank and refuse the
same things. Posting the promotion and giving the roles stays in the "promotion" listener (on_promotion.py).

The server's /promote follows Promo.System.type: "single" (one ladder), "multi" (a ladder per department) or
anything else (you pick the role).
"""

import random
import string
from datetime import datetime, timedelta


def System(config: dict) -> str:
    Type = ((config.get("Promo") or {}).get("System") or {}).get("type")
    return Type if Type in ("single", "multi") else "og"


def Departments(config: dict) -> list[dict]:
    Raw = (((config.get("Promo") or {}).get("System") or {}).get("multi") or {}).get("Departments") or []
    return [D for Sub in Raw for D in Sub if isinstance(D, dict) and D.get("name")]


def Ladder(config: dict, guild, department: str | None = None) -> list | None:
    """The ranks, lowest first. None when the department doesn't exist."""
    if System(config) == "single":
        Ids = (((config.get("Promo") or {}).get("System") or {}).get("single") or {}).get("Hierarchy", [])
    else:
        Dept = next((D for D in Departments(config) if D.get("name") == department), None)
        if not Dept:
            return None
        Ids = Dept.get("ranks", [])
    return sorted((R for R in (guild.get_role(int(I)) for I in Ids) if R is not None), key=lambda R: R.position)


def Next(ladder: list, manager, member, skip=None) -> tuple:
    """
    (previous, new, problem) like /promote: `skip` jumps to a rank; otherwise the one after their highest
    (the first if they have none). problem: "skip_not_allowed" | "not_allowed" | "top" | None.
    """
    Held = [R for R in ladder if R in getattr(member, "roles", [])]
    Previous = max(Held, key=lambda R: R.position) if Held else None
    Top = manager.top_role.position
    if skip is not None and skip in ladder and Top <= skip.position:
        return Previous, skip, "skip_not_allowed"
    New = skip
    if New is None:
        if not Held:
            New = ladder[0] if ladder else None
        else:  # the rank after their highest one (with two ladder roles, the old loop stopped at the lowest)
            I = ladder.index(Previous)
            New = ladder[I + 1] if I + 1 < len(ladder) else None
    if New is not None and Top <= New.position:
        return Previous, New, "not_allowed"
    if New is None:
        return Previous, None, "top"
    return Previous, New, None


async def OnCooldown(db, guild_id: int, user_id: int, days) -> datetime | None:
    """When they can be promoted again, if the server's Promo.Cooldown hasn't passed yet."""
    try:
        Days = int(days)
    except (TypeError, ValueError):
        return None
    if Days <= 0:
        return None
    Doc = await db["Cooldown"].find_one({"User": user_id, "Guild": guild_id})
    Last = (Doc or {}).get("LastPromoted")
    if isinstance(Last, datetime) and datetime.now() - Last < timedelta(days=Days):
        return Last + timedelta(days=Days)
    return None


def Document(guild_id: int, manager_id: int, staff_id: int, reason: str, new, previous, system: str,
             department: str | None = None, skip: str | None = None, source: str | None = None) -> dict:
    Doc = {
        "management": manager_id,
        "staff": staff_id,
        "reason": reason,
        "random_string": "".join(random.choices(string.ascii_uppercase + string.digits, k=10)),
        "new": new.id,
        "previous": previous.id if previous else None,
        "guild_id": guild_id,
        "jump_url": None,
        "timestamp": datetime.now(),
        "annonymous": False,
    }
    if system == "single":
        Doc["Modmail System"] = "single"
        Doc["single"] = {"SkipTo": skip}
    elif system == "multi":
        Doc["Modmail System"] = "Multi Hierarchy"
        Doc["multi"] = {"Department": department, "SkipTo": skip}
    if source:
        Doc["Source"] = source  # "web": promoted from the website
    return Doc
