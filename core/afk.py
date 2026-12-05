"""
/afk [razón]: one command. LOJI puts "[AFK]" in front of their nickname; when someone mentions them she answers
that they're away (and why); when they write again she gives the nickname back and tells them how long they were
away and where they were mentioned (with links).

Only who wrote and whom they mentioned is used, never the text of the messages.
"""

import re
from datetime import datetime, timedelta, timezone

COLLECTION = "afk"
TAG = "[AFK] "
NICK_MAX = 32
REASON_MAX = 200
MAX_MENTIONS = 25  # kept per person (the newest)
SHOWN = 10  # listed when they come back
GRACE = timedelta(seconds=10)  # a message right after /afk doesn't count as coming back
NOTICE_COOLDOWN = 30  # seconds: one "is AFK" answer per AFK person and channel


def Now() -> datetime:
    return datetime.now(timezone.utc)


def Aware(dt):
    return dt.replace(tzinfo=timezone.utc) if dt is not None and dt.tzinfo is None else dt


def AfkNick(display_name: str) -> str:
    """'[AFK] name', cut to Discord's 32 characters (never twice)."""
    Name = display_name[len(TAG):] if display_name.startswith(TAG) else display_name
    return (TAG + Name)[:NICK_MAX]


def Duration(seconds: float) -> str:
    """1 h 31 min · 5 min · 40 s · 2 días 3 h"""
    S = max(0, int(seconds))
    Days, S = divmod(S, 86400)
    Hours, S = divmod(S, 3600)
    Minutes, S = divmod(S, 60)
    Parts = []
    if Days:
        Parts.append(f"{Days} día{'s' if Days != 1 else ''}")
    if Hours:
        Parts.append(f"{Hours} h")
    if Minutes and not Days:
        Parts.append(f"{Minutes} min")
    if not Parts:
        Parts.append(f"{S} s")
    return " ".join(Parts)


def CleanReason(text: str | None) -> str | None:
    Text = " ".join((text or "").split())[:REASON_MAX]
    return Text or None


EMOJI = re.compile(r"<(a?):(\w{2,32}):(\d{15,21})>")


def Safe(text: str) -> str:
    """Escapes markdown but leaves custom emojis (<:name:id>) whole: escaping the _ in their name breaks them."""
    import discord

    Out, Last = [], 0
    for M in EMOJI.finditer(text or ""):
        Out.append(discord.utils.escape_markdown(text[Last:M.start()]))
        Out.append(M.group(0))
        Last = M.end()
    Out.append(discord.utils.escape_markdown((text or "")[Last:]))
    return "".join(Out)


def IsBack(since: datetime, now: datetime) -> bool:
    return now - Aware(since) >= GRACE
