"""
Karma (/karma dar · quitar · ver, /top karma): to show off. It shows on /perfil.

- Who can give: whoever has the required role (by default the first rank role, Visitante).
- How many a day (from the server's midnight): 3, boosters 5, VIP tiers (Ícono and up) 7. The best one counts.
- Taking away has its own count: 3 a day, VIP tiers 5 (boosters don't get more). Same rules otherwise: the
  required role, `per_target` a day to the same person, never yourself. Karma never goes below 0.
- At most `per_target` (1) a day to the same person, never to yourself.
"""

from datetime import datetime, timedelta, timezone

LOG = "karma_log"  # {"guild_id", "giver", "receiver", "at", "reason", "kind"}; no kind = given, "take" = taken away
TAKE = "take"

SETTINGS = {
    "role": None,  # None = the first rank role (Visitante)
    "daily": 3,
    "daily_booster": 5,
    "daily_vip": 7,
    "per_target": 1,
    "take_daily": 3,
    "take_daily_vip": 5,
}
REASON_MAX = 150


def Now() -> datetime:
    return datetime.now(timezone.utc)


def DayStart(now: datetime, utc_offset: float) -> datetime:
    """The server's last midnight, in UTC."""
    Local = now + timedelta(hours=float(utc_offset))
    Midnight = Local.replace(hour=0, minute=0, second=0, microsecond=0)
    return Midnight - timedelta(hours=float(utc_offset))


def Allowance(booster: bool, vip_tier: str | None, s: dict) -> int:
    Options = [int(s["daily"])]
    if booster:
        Options.append(int(s["daily_booster"]))
    if vip_tier:
        Options.append(int(s["daily_vip"]))
    return max(Options)


def TakeAllowance(vip_tier: str | None, s: dict) -> int:
    """How many karma someone can take away a day: everyone 3, VIP tiers 5."""
    Base = int(s.get("take_daily", SETTINGS["take_daily"]))
    return max(Base, int(s.get("take_daily_vip", SETTINGS["take_daily_vip"]))) if vip_tier else Base


def KindFilter(take: bool) -> dict:
    """Log entries of one kind (entries from before taking existed have no kind: they're gifts)."""
    return {"kind": TAKE} if take else {"kind": {"$ne": TAKE}}


def RequiredRole(s: dict, levels: dict) -> int | None:
    """The role needed to give karma: the configured one, or the first rank role."""
    if s.get("role"):
        return s["role"]
    Rewards = sorted([R for R in levels.get("roles") or [] if R.get("role")], key=lambda R: int(R["xp"]))
    return Rewards[0]["role"] if Rewards else None


def CleanReason(text: str | None) -> str | None:
    import re

    Text = re.sub(r"<[@#][!&]?\d+>|https?://\S+|discord\.gg/\S+|@(everyone|here)", "", text or "")
    Text = " ".join(Text.split())[:REASON_MAX]
    return Text or None
