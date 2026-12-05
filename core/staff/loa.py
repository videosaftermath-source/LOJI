"""
Requesting a leave of absence: the rules and the document, shared by /loa request and the website so both
behave exactly the same. Posting the request in the LOA channel stays in cogs/Events/on_leave.py
(the "leave_request" event), whoever asked.
"""

import random
import string
from datetime import datetime, timedelta

MIN = timedelta(days=1)
MAX = timedelta(days=1000)


async def Open(db, guild_id: int, user_id: int) -> dict | None:
    """The member's active LOA or pending request: only one at a time."""
    return await db["loa"].find_one(
        {"user": user_id, "guild_id": guild_id, "$or": [{"active": True, "request": False}, {"request": True}]}
    )


async def Pending(db, guild_id: int, user_id: int) -> dict | None:
    return await db["loa"].find_one({"user": user_id, "guild_id": guild_id, "active": False, "request": True})


def Problem(end: datetime, now: datetime | None = None) -> str | None:
    """None if the dates are fine; otherwise "past", "too_long" or "too_short" (each side words it its own way)."""
    Now = now or datetime.now()
    if end < Now:
        return "past"
    if end > Now + MAX:
        return "too_long"
    if end < Now + MIN:
        return "too_short"
    return None


def Document(member, guild_id: int, start: datetime, end: datetime, reason: str, scheduled: bool,
             warnings: list[str], source: str | None = None) -> dict:
    Avatar = getattr(member, "display_avatar", None)
    Doc = {
        "LoaID": "".join(random.choices(string.ascii_letters + string.digits, k=8)),
        "user": member.id,
        "ExtendedUser": {"id": member.id, "name": member.name, "thumbnail": getattr(Avatar, "url", None)},
        "guild_id": guild_id,
        "start_time": start,
        "end_time": end,
        "reason": reason,
        "active": False,
        "request": True,
        "scheduled": scheduled,
        "Warnings": warnings,
        "AddedTime": {"Time": 0, "Reason": None, "Log": []},
        "RemovedTime": {"Duration": 0, "Log": []},
    }
    if source:
        Doc["Source"] = source  # "web": asked from the website
    return Doc
