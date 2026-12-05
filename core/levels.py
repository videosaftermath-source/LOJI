"""
Levels (the "new era" after Tatsu): XP for chatting in the chosen channels, roles by XP, multipliers.

- Like Tatsu: 10-190 XP (random) per message, at most once every 2 minutes per person.
- Multipliers: the best one among the member's roles (they don't stack), times the supporter bonus (+20 % with
  the tag or the vanity, as the supporters card promises).
- Roles by XP (the same thresholds as with Tatsu). By default only the highest one reached is kept; it can stack.
- People see points (no level numbers), like Tatsu's rank card. Level() is kept for internal use only.
- Weekends (x1.5) and temporary XP events (x2 for the launch...): the bigger one counts; they multiply the rest.
- Tatsu's all-time ranking is kept as a snapshot ("Era Tatsu"): a hall of fame and a role, no XP.

Pure logic here (no Discord), so it can be tested.
"""

import math
import random
from datetime import datetime, timedelta, timezone

LEVELS = "levels"  # "<guild>:<user>" -> {"xp", "last_at", "messages"}
TATSU = "tatsu_era"  # "<guild>:<user>" -> {"score", "rank"} (the snapshot)
CURVE = 68
TATSU_API = "https://api.tatsu.gg/v1"
TATSU_PAGE = 100
TATSU_DELAY = 1.1  # seconds between requests (Tatsu allows 60 a minute)

SETTINGS = {
    "enabled": False,  # LOJI gives XP (turn it on at the launch, once Tatsu's levels are off)
    "channels": [],  # where chatting gives XP (their threads too)
    "min_xp": 10,
    "max_xp": 190,
    "cooldown": 120,  # seconds
    "roles": [],  # [{"role": id, "xp": 5000}]
    "stack": False,  # False: only the highest role reached; True: all of them
    "multipliers": [],  # [{"role": id, "x": 1.5}]
    "supporter_bonus": 1.2,  # with the tag or the vanity
    "curve": 68,  # level n needs curve * n² XP (68 = Tatsu's)
    "weekend_x": 1.5,  # Saturday and Sunday (1 = off)
    "utc_offset": -5,  # the server's hour, for the weekend
    "event_x": 1.0,  # a temporary XP event (x2 for the launch weekend...)
    "event_until": None,
    "role_message": "{user} ahora es **{rol}**. Siguiente parada: {siguiente}.",
    "approval_channel": None,  # where staff approve the banners people upload
    "display_name": "Sótano Social",  # the server's name on the images (the real one has symbols fonts can't draw)
    "tatsu_key": None,
    "era_role": None,  # the "Era Tatsu" role
    "era_min": 5000,  # Tatsu score needed for it
    "imported": None,  # {"at", "count", "by"} once the snapshot is taken
}


def Now() -> datetime:
    return datetime.now(timezone.utc)


def Level(xp: int, curve: int = CURVE) -> int:
    return int(math.isqrt(max(0, int(xp)) // max(1, int(curve))))


def XpFor(level: int, curve: int = CURVE) -> int:
    return int(curve) * level * level


def Progress(xp: int, curve: int = CURVE) -> tuple[int, int, int]:
    """(level, XP into this level, XP this level takes)."""
    Lv = Level(xp, curve)
    return Lv, int(xp) - XpFor(Lv, curve), XpFor(Lv + 1, curve) - XpFor(Lv, curve)


def Aware(dt):
    return dt.replace(tzinfo=timezone.utc) if dt is not None and dt.tzinfo is None else dt


def TimeBonus(settings: dict, now: datetime) -> tuple[float, str | None]:
    """(XP multiplier for right now, why): the weekend or a running XP event; if both, the bigger one."""
    Options = [(1.0, None)]
    Local = now + timedelta(hours=float(settings.get("utc_offset") or 0))
    if float(settings.get("weekend_x") or 1) > 1 and Local.weekday() >= 5:
        Options.append((float(settings["weekend_x"]), "fin de semana"))
    Until = Aware(settings.get("event_until"))
    if float(settings.get("event_x") or 1) > 1 and Until and now < Until:
        Options.append((float(settings["event_x"]), "evento"))
    return max(Options, key=lambda O: O[0])


def Bar(done: int, total: int, width: int = 14) -> str:
    Filled = 0 if total <= 0 else min(width, round(width * done / total))
    return "▰" * Filled + "▱" * (width - Filled)


def Multiplier(role_ids: set[int], multipliers: list[dict], supporter: bool, supporter_bonus: float) -> float:
    Best = max([float(M["x"]) for M in multipliers or [] if M["role"] in role_ids] or [1.0])
    return round(Best * (float(supporter_bonus) if supporter else 1.0), 4)


def Grant(settings: dict, multiplier: float, rng: random.Random | None = None) -> int:
    Low, High = sorted((int(settings["min_xp"]), int(settings["max_xp"])))
    return max(1, int(round((rng or random).randint(Low, High) * multiplier)))


def Rewards(settings: dict) -> list[dict]:
    return sorted([R for R in settings.get("roles") or [] if R.get("role")], key=lambda R: int(R["xp"]))


def Reached(xp: int, settings: dict) -> list[int]:
    """The reward roles this much XP has reached, lowest first."""
    return [R["role"] for R in Rewards(settings) if int(xp) >= int(R["xp"])]


def RoleChanges(member_roles: set[int], xp: int, settings: dict) -> tuple[set[int], set[int]]:
    """(roles to add, roles to remove) so the member has the right reward roles for their XP."""
    All = {R["role"] for R in Rewards(settings)}
    Got = Reached(xp, settings)
    Should = set(Got) if settings.get("stack") else ({Got[-1]} if Got else set())
    return Should - member_roles, (member_roles & All) - Should


def NextReward(xp: int, settings: dict) -> dict | None:
    return next((R for R in Rewards(settings) if int(R["xp"]) > int(xp)), None)


def Coins(n: int) -> str:
    return f"{int(n):,}".replace(",", ".")
