"""
Active tickets board: what's open, who has it and who is waiting on whom.

Status of an open ticket (most urgent first):
  unclaimed     nobody claimed it                       (waiting since it opened)
  staff         the user wrote and nobody answered yet  (waiting since afk.pending_since)
  user          staff answered; the user hasn't replied (since afk.staff_last)
  paused        staff turned the reminders off with /ticket recordatorios ("afk_off")

Used by /ticket activos (staff, private) and the live board that LOJI edits every 15 minutes.
"""

from collections import Counter
from datetime import datetime, timedelta, timezone

ORDER = ("unclaimed", "staff", "user", "paused")
EMOJI = {"unclaimed": "🔴", "staff": "🟠", "user": "🟡", "paused": "⏸️"}
LABEL = {"unclaimed": "Sin reclamar", "staff": "Esperando al staff", "user": "Esperando al usuario", "paused": "Pausados"}
PAGE = 8
# Only moderation's day-to-day tickets: Soporte General and Reportes (the reports panel is called "so").
# Applications, selfie verification and Growth's panels (partners, alliances) are left out.
DESC_MAX = 90


def Aware(dt):
    if dt is None:
        return None
    if isinstance(dt, (int, float)):
        return datetime.fromtimestamp(dt, timezone.utc)
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def Claimer(t: dict):
    return (t.get("claimed") or {}).get("claimer")


def Status(t: dict) -> str:
    if t.get("afk_off"):
        return "paused"
    if not Claimer(t):
        return "unclaimed"
    if (t.get("afk") or {}).get("pending_since"):
        return "staff"
    return "user"


def Since(t: dict) -> datetime | None:
    """Since when the ticket is in its current state."""
    Afk = t.get("afk") or {}
    S = Status(t)
    if S == "staff":
        return Aware(Afk.get("pending_since"))
    if S == "user":
        return Aware(Afk.get("staff_last")) or Aware((t.get("claimed") or {}).get("claimedAt"))
    return Aware(t.get("opened"))


def Describe(t: dict) -> str:
    """The first answer of the ticket's form (the case, in the user's words), shortened."""
    for V in (t.get("responses") or {}).values():
        V = " ".join(str(V).split())
        if V:
            return V if len(V) <= DESC_MAX else V[: DESC_MAX - 1].rstrip() + "…"
    return ""


def Kind(panel) -> str | None:
    """ "Reporte" / "Soporte" for the panels on the board; None for the rest."""
    P = str(panel or "").strip().lower()
    if P == "so" or "report" in P:
        return "Reporte"
    if "soporte" in P:
        return "Soporte"
    return None


def Moderation(tickets: list[dict]) -> list[dict]:
    """Only Soporte General and Reportes."""
    return [t for t in tickets if Kind(t.get("panel"))]


def Sort(tickets: list[dict]) -> list[dict]:
    """Most urgent first; inside a status, the one waiting longest first."""
    Far = datetime.max.replace(tzinfo=timezone.utc)
    return sorted(tickets, key=lambda t: (ORDER.index(Status(t)), Since(t) or Far))


def Filter(tickets: list[dict], which: str = "todos", member_id: int | None = None, panel: str | None = None) -> list[dict]:
    Out = tickets
    if which == "sin_reclamar":
        Out = [t for t in Out if Status(t) == "unclaimed"]
    elif which == "esperando":
        Out = [t for t in Out if Status(t) in ("unclaimed", "staff")]
    elif which == "mios" and member_id:
        Out = [t for t in Out if Claimer(t) == member_id]
    if panel:
        P = panel.lower()
        Out = [t for t in Out if P in str(t.get("panel") or "").lower()]
    return Out


def Stamp(dt: datetime | None, style: str = "R") -> str:
    return f"<t:{int(dt.timestamp())}:{style}>" if dt else "—"


def Line(t: dict) -> str:
    S = Status(t)
    Parts = [f"{EMOJI[S]} <#{t['ChannelID']}>", Kind(t.get("panel")) or str(t.get("panel") or "—"), f"<@{t['UserID']}>"]
    if S == "unclaimed":
        Parts.append(f"abierto {Stamp(Since(t))}")
    elif S == "staff":
        Parts.append(f"<@{Claimer(t)}> · sin respuesta desde {Stamp(Since(t))}")
    elif S == "user":
        Parts.append(f"<@{Claimer(t)}> · respondió {Stamp(Since(t))}")
    else:
        Parts.append(f"<@{Claimer(t)}>" if Claimer(t) else "sin reclamar")
    Text = " · ".join(Parts)
    D = Describe(t)
    return Text + (f"\n-# {D}" if D else "")


def Summary(open_tickets: list[dict], closed_recent: list[dict], now: datetime) -> dict:
    """Counts by status and panel, staff load, the oldest unclaimed and the average time to claim (last 7 days)."""
    By = Counter(Status(t) for t in open_tickets)
    Panels = Counter(Kind(t.get("panel")) or str(t.get("panel") or "—") for t in open_tickets)
    Load = Counter(Claimer(t) for t in open_tickets if Claimer(t))
    Unclaimed = [Since(t) for t in open_tickets if Status(t) == "unclaimed" and Since(t)]
    Waits = []
    for t in closed_recent + open_tickets:
        Opened, At = Aware(t.get("opened")), Aware((t.get("claimed") or {}).get("claimedAt"))
        if Opened and At and At >= Opened and now - Opened <= timedelta(days=7):
            Waits.append((At - Opened).total_seconds())
    return {
        "total": len(open_tickets),
        "by": {S: By.get(S, 0) for S in ORDER},
        "panels": Panels.most_common(),
        "load": Load.most_common(),
        "oldest_unclaimed": min(Unclaimed) if Unclaimed else None,
        "avg_claim_seconds": sum(Waits) / len(Waits) if Waits else None,
        "claims_counted": len(Waits),
    }


def Duration(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    M = int(seconds // 60)
    if M < 60:
        return f"{M} min"
    H, M = divmod(M, 60)
    if H < 24:
        return f"{H} h {M} min" if M else f"{H} h"
    D, H = divmod(H, 24)
    return f"{D} d {H} h" if H else f"{D} d"


def SummaryText(s: dict) -> str:
    if not s["total"]:
        return "✅ **No hay tickets abiertos.**"
    Head = " · ".join(f"{EMOJI[S]} **{s['by'][S]}** {LABEL[S].lower()}" for S in ORDER if s["by"][S])
    Lines = [f"**{s['total']}** abiertos · " + Head]
    if s["oldest_unclaimed"]:
        Lines.append(f"⏳ El que más espera sin reclamar se abrió {Stamp(s['oldest_unclaimed'])}")
    Lines.append("📂 " + " · ".join(f"{P} **{N}**" for P, N in s["panels"][:6]))
    if s["avg_claim_seconds"] is not None:
        Lines.append(f"⏱️ Tiempo medio hasta que se reclama (7 días): **{Duration(s['avg_claim_seconds'])}**")
    if s["load"]:
        Lines.append("👥 " + " · ".join(f"<@{U}> {N}" for U, N in s["load"][:8]))
    return "\n".join(Lines)


def Pages(tickets: list[dict], per: int = PAGE) -> list[list[dict]]:
    T = Sort(tickets)
    return [T[I : I + per] for I in range(0, len(T), per)] or [[]]
