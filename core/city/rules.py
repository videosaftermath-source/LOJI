"""
City rules, pure so they can be tested and shared by Discord and the website.

- One house per member (Hutongs, Sanlitun or a residential barrio). Boosters may have two, plus one plot in Torre del Tambor.
- And one apartment for everyone, in the Torres Jingshan (an ordinary one or a tower's penthouse).
- Hutongs need the "Asentado" level role (or any level role above it). Sanlitun needs a paid VIP tier.
  Torre del Tambor needs boosting (Estrella and Leyenda count as boosters, like the rest of the booster perks).
- Rent is weekly and free if the owner was active that week (chatted at least once and got paid for it).
  Otherwise LOJI charges a share of the plot's price; two unpaid weeks in a row and the plot is free again.
- Losing the role a plot needs (stopping a boost, losing VIP or the level role) gives GRACE_DAYS to get it back.
- Leaving a plot gives back part of what it cost.
"""

from datetime import datetime, timedelta, timezone

from core.city import plan as P

PLOTS = "city_plots"
ITEMS = "city_items"  # furniture (core/city/home.py)
MESSAGES = "city_messages"  # messages per member per day, for the rent  # one document per owned plot: "<guild>:<plot id>"
WEEK = timedelta(days=7)

SETTINGS = {
    "enabled": True,
    "channel": None,  # where LOJI keeps the city image (updated every few minutes)
    "message_id": None,
    "hutong_role": 1396677893672800257,  # "Asentado": the level that unlocks the hutongs
    # About 3 weeks of the median active balance (1.077) for a normal house; more for the closed barrios.
    "prices": {"hutongs": 8000, "gulou": 2000, "sanlitun": 5000, "xicheng": 3000, "dongcheng": 3000, "fengtai": 3000,
               "guomao": 3000, "torres": 1000, "penthouses": 8000},
    "rent_percent": 50,  # weekly rent for inactive owners, as a share of the price
    "active_messages": 200,  # messages in the rent week (the ones the economy pays for) that make the rent free
    "grace_hours": 24,  # after losing the role a plot needs
    "unpaid_weeks": 2,  # unpaid weeks in a row before the plot is lost
    "upgrade": [1, 2],  # house level 2 and 3 cost this many times the plot's price (rent doesn't change)
    "furniture": {},  # price changes for the furniture: {"cama": 1500}
    "max_items": 150,  # furniture one person can own
    "emperor": None,  # who lives in the palace
    "council": [None, None, None, None, None],  # who lives in each of the Council's houses
    "gallery_channel": None,  # private channel where LOJI keeps the pictures of the Cuadros
}


class CityError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def Now() -> datetime:
    return datetime.now(timezone.utc)


def Aware(dt):
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def Merge(settings: dict | None) -> dict:
    Out = {**SETTINGS, **(settings or {})}
    Out["prices"] = {**SETTINGS["prices"], **((settings or {}).get("prices") or {})}
    return Out


def Price(settings: dict, barrio: str) -> int:
    return max(0, int(Merge(settings)["prices"].get(barrio, 0)))


def Rent(settings: dict, barrio: str) -> int:
    S = Merge(settings)
    return max(1, round(Price(S, barrio) * int(S["rent_percent"]) / 100)) if Price(S, barrio) else 0


SELL_PERCENT = 90  # selling anything back to LOJI (a plot, furniture, clothes) gives this % of what it cost...
SELL_TAX = 3  # ...minus this tax on that amount


def SellBack(paid: int) -> tuple[int, int]:
    """(what you get, the tax) for something that cost `paid`: SELL_PERCENT % of it, minus SELL_TAX % of that."""
    Base = max(0, int(paid)) * SELL_PERCENT // 100
    Tax = -(-Base * SELL_TAX // 100) if Base else 0
    return Base - Tax, Tax


def Refund(settings: dict, paid: int) -> int:
    """What leaving a plot gives back."""
    return SellBack(paid)[0]


def Key(guild_id: int, plot_id: str) -> str:
    return f"{guild_id}:{plot_id}"


def LevelAtLeast(role_ids, level_roles: list[dict], needed: int | None) -> bool:
    """Has the needed level role, or any level role worth at least as much XP."""
    if not needed:
        return True
    Ids = {int(R) for R in role_ids}
    if int(needed) in Ids:
        return True
    Xp = {int(R["role"]): int(R.get("xp") or 0) for R in level_roles or [] if R.get("role")}
    if int(needed) not in Xp:
        return False
    return any(Xp.get(R, -1) >= Xp[int(needed)] for R in Ids)


def Qualifies(barrio: str, who: dict, settings: dict) -> str | None:
    """None if the member may own a plot in this barrio, otherwise why not.
    who: {"roles": [ids], "level_roles": [...], "booster": bool, "vip": tier or None}."""
    if barrio == "hutongs" and not LevelAtLeast(who.get("roles") or [], who.get("level_roles") or [], Merge(settings)["hutong_role"]):
        return "level"
    if barrio == "gulou" and not who.get("booster"):
        return "booster"
    if barrio == "sanlitun" and not who.get("vip"):
        return "vip"
    return None


WHY = {
    "level": "Los Hutongs se desbloquean con el rol Asentado.",
    "booster": "La Torre del Tambor es solo para boosters.",
    "vip": "Sanlitun es solo para VIP de pago (Ícono, Estrella o Leyenda).",
}


def CanBuy(plot_id: str, owned: list[dict], who: dict, settings: dict) -> tuple[dict, str | None]:
    """(plot, problem): problem is None or a message for the member. owned: the member's plots (documents)."""
    Plot = P.Plot(plot_id)
    if not Plot:
        raise CityError("Esa parcela no existe.", 404)
    Why = Qualifies(Plot["barrio"], who, settings)
    if Why:
        return Plot, WHY[Why]
    Kind = P.BARRIOS[Plot["barrio"]]["kind"]
    if sum(P.BARRIOS.get(D.get("barrio"), {}).get("kind") == Kind for D in owned) >= Limit(Kind, who):
        if Kind == "booster":
            return Plot, "Ya tienes una parcela de booster."
        if Kind == "apartment":
            return Plot, "Ya tienes apartamento. Deja el tuyo antes de comprar otro."
        return Plot, ("Ya tienes tus 2 casas." if who.get("booster") else "Ya tienes casa. Deja la tuya antes de comprar otra.")
    return Plot, None


def Limit(kind: str, who: dict) -> int:
    """How many plots of a kind a member may have: one house (two for boosters) and one booster plot."""
    return 2 if kind == "home" and who.get("booster") else 1


def Active(messages: int, settings: dict) -> bool:
    """Enough messages in the rent week to live there for free."""
    return int(messages or 0) >= int(Merge(settings)["active_messages"])


def AfterUnpaid(doc: dict, settings: dict) -> tuple[int, bool]:
    """(unpaid weeks in a row, lose it now)."""
    Unpaid = int(doc.get("unpaid") or 0) + 1
    return Unpaid, Unpaid >= int(Merge(settings)["unpaid_weeks"])


def GraceStep(doc: dict, qualifies: bool, settings: dict, now: datetime) -> str:
    """"ok", "start" (just lost the role), "wait" (inside the grace) or "lose"."""
    if qualifies:
        return "ok"
    Lost = Aware(doc.get("lost_at"))
    if not Lost:
        return "start"
    return "lose" if now - Lost >= timedelta(hours=int(Merge(settings)["grace_hours"])) else "wait"
