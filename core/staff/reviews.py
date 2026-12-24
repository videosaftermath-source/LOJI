"""
Weekly staff reviews (/gestion): every supervisor is given some helpers, and each week writes a comment on each of
them. When the week closes, LOJI posts every comment in the reviews channel (and who was left without one), and a
new week starts. A day before the close, supervisors with comments still pending get a reminder by DM.

Who assigns: the Consejo Supremo and the Shogun (the same roles that decide staff applications) or an admin.
Pure logic here (no Discord), so it can be tested.
"""

from datetime import datetime, timedelta

from core.weekly import Aware, NextClose, WeekId

ASSIGN = "staff_assign"  # {"guild_id", "supervisor", "helper", "by", "at"}
NOTES = "staff_reviews"  # {"guild_id", "week", "supervisor", "helper", "text", "at"}
TEXT_MAX = 1000
REMIND_BEFORE = timedelta(hours=24)

SETTINGS = {
    "channel": None,  # where the week's comments are posted
    "close_day": 6,  # 0 = Monday … 6 = Sunday
    "close_time": "23:59",  # server time (the levels' UTC offset)
    "next_close": None,
    "reminded": None,  # the week whose reminder was already sent
}


def Week(now: datetime, s: dict, utc_offset: float) -> tuple[str, datetime]:
    """(id of the running week, its close): the stored close while it's ahead, otherwise the next one."""
    Close = Aware(s.get("next_close"))
    if not Close or now >= Close:
        Close = NextClose(now, s, utc_offset)
    return WeekId(Close), Close


def Due(now: datetime, s: dict) -> bool:
    Close = Aware(s.get("next_close"))
    return bool(Close and now >= Close)


def RemindNow(now: datetime, s: dict) -> bool:
    Close = Aware(s.get("next_close"))
    return bool(Close and Close - REMIND_BEFORE <= now < Close and s.get("reminded") != WeekId(Close))


def Pending(assignments: list[dict], notes: list[dict]) -> dict[int, list[int]]:
    """supervisor -> helpers still without a comment this week."""
    Done = {(N["supervisor"], N["helper"]) for N in notes}
    Out: dict[int, list[int]] = {}
    for A in assignments:
        if (A["supervisor"], A["helper"]) not in Done:
            Out.setdefault(A["supervisor"], []).append(A["helper"])
    return Out


def Report(assignments: list[dict], notes: list[dict]) -> dict[int, list[tuple[int, str | None]]]:
    """supervisor -> [(helper, comment or None)], in the order they were assigned; comments on helpers no longer
    assigned still show (they were written this week)."""
    ByPair = {(N["supervisor"], N["helper"]): N["text"] for N in notes}
    Out: dict[int, list[tuple[int, str | None]]] = {}
    for A in assignments:
        Out.setdefault(A["supervisor"], []).append((A["helper"], ByPair.pop((A["supervisor"], A["helper"]), None)))
    for (Sup, Helper), Text in ByPair.items():
        Out.setdefault(Sup, []).append((Helper, Text))
    return Out


def CleanText(text: str) -> str:
    return (text or "").replace("@everyone", "@\u200beveryone").replace("@here", "@\u200bhere").strip()[:TEXT_MAX]
