"""
The weekly top: points earned chatting during the week (apart from the total). When the week closes (a day and
hour of the server's choice), the top N get prizes: a shared "Top semanal" role, up to 3 roles per position, coins and a
coin (economy) multiplier for the following week. LOJI posts the podium as an image and starts a new week.

Pure logic here (no Discord), so it can be tested.
"""

from datetime import datetime, timedelta, timezone

WEEK = "levels_week"  # {"guild_id", "week", "user_id", "xp"}: one per person and week
DAYS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MAX_POSITIONS = 10

SETTINGS = {
    "enabled": False,
    "channel": None,  # where the podium is posted
    "role": None,  # the "Top semanal" role for every winner (kept for the week)
    "positions": 3,
    "prizes": [  # one per position: up to 3 roles, coins, and a coin multiplier for the next week
        {"roles": [], "coins": 5000, "x": 1.2},
        {"roles": [], "coins": 3000, "x": 1.1},
        {"roles": [], "coins": 1500, "x": 1.0},
    ],
    "close_day": 6,  # 0 = Monday … 6 = Sunday
    "close_time": "23:59",
    "banner": "07_geometrico_seigaiha",  # one of the server's banners (assets/banners)
    "next_close": None,
    "last_week": None,
    "winners": [],  # last week's winners (their roles go at the next close)
    "bonus": {},  # str(user id) -> multiplier, until bonus_until
    "bonus_until": None,
}


def Now() -> datetime:
    return datetime.now(timezone.utc)


def Aware(dt):
    return dt.replace(tzinfo=timezone.utc) if dt is not None and dt.tzinfo is None else dt


def ParseTime(text: str) -> tuple[int, int]:
    """'23:59' -> (23, 59). Raises ValueError."""
    Parts = (text or "").strip().replace(".", ":").split(":")
    Hour, Minute = int(Parts[0]), int(Parts[1]) if len(Parts) > 1 and Parts[1] else 0
    if not (0 <= Hour <= 23 and 0 <= Minute <= 59):
        raise ValueError("hora")
    return Hour, Minute


def ParseDay(text: str) -> int:
    T = (text or "").strip().lower().replace("é", "e").replace("á", "a")
    for I, D in enumerate(DAYS):
        if T and D.replace("é", "e").replace("á", "a").startswith(T[:3]):
            return I
    raise ValueError("día")


def NextClose(now: datetime, s: dict, utc_offset: float) -> datetime:
    """The next close (in UTC) strictly after `now`."""
    Hour, Minute = ParseTime(s["close_time"])
    Local = now + timedelta(hours=float(utc_offset))
    Candidate = Local.replace(hour=Hour, minute=Minute, second=0, microsecond=0) + timedelta(days=(int(s["close_day"]) - Local.weekday()) % 7)
    if Candidate <= Local:
        Candidate += timedelta(days=7)
    return Candidate - timedelta(hours=float(utc_offset))


def WeekId(close: datetime) -> str:
    return Aware(close).strftime("%Y-%m-%dT%H:%M")


def CurrentWeek(now: datetime, s: dict, utc_offset: float) -> str:
    """The week points earned now belong to: the one that closes next (or the pending one, if it's overdue)."""
    Pending = Aware(s.get("next_close"))
    if Pending and now < Pending:
        return WeekId(Pending)
    return WeekId(NextClose(now, s, utc_offset))


def Bonus(s: dict, user_id: int, now: datetime) -> float:
    Until = Aware(s.get("bonus_until"))
    if not Until or now >= Until:
        return 1.0
    return float((s.get("bonus") or {}).get(str(user_id), 1.0))


# In memory: each server's podium bonus, read by the economy on every payout (it can't wait for the database).
_bonus: dict[int, dict] = {}


def Remember(guild_id: int, s: dict | None):
    """Keeps the podium bonus of a server (called by the weekly loop every minute and at each close)."""
    if s and s.get("enabled") and s.get("bonus"):
        _bonus[guild_id] = {"bonus": dict(s["bonus"]), "bonus_until": s.get("bonus_until")}
    else:
        _bonus.pop(guild_id, None)


def CoinBonus(guild_id: int, user_id: int, now: datetime | None = None) -> float:
    """Last week's podium: a multiplier on the coins earned this week."""
    S = _bonus.get(guild_id)
    return Bonus(S, user_id, now or Now()) if S else 1.0


MAX_PRIZE_ROLES = 3


def PrizeRoles(prize: dict) -> list[int]:
    """The roles of a prize (up to 3). Old prizes saved a single "role"."""
    Ids = list(prize.get("roles") or ([prize["role"]] if prize.get("role") else []))
    return [int(I) for I in dict.fromkeys(Ids) if I][:MAX_PRIZE_ROLES]


def Prize(s: dict, position: int) -> dict:
    """The prize for a position (1 = first); positions without one get nothing extra."""
    Prizes = s.get("prizes") or []
    Base = {"roles": [], "coins": 0, "x": 1.0}
    Found = {**Base, **(Prizes[position - 1] if position - 1 < len(Prizes) else {})}
    Found["roles"] = PrizeRoles(Found)
    Found.pop("role", None)
    return Found


def AllPrizeRoles(s: dict) -> set[int]:
    """Every role any position can win (to take them back at the next close)."""
    return {I for P in s.get("prizes") or [] for I in PrizeRoles(P)}
