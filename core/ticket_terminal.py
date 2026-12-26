"""
The active tickets board drawn as a moderation terminal (SCP-style: phosphor green on black, scanlines).

Draw(rows, summary, now) -> PNG bytes. Each row is a plain dict (built by the cog from a ticket):
  status   "unclaimed" | "staff" | "user" | "paused"
  channel  channel name        panel   panel name
  user     who opened it       claimer who has it ("" = nobody)
  since    datetime of the current state (opened / waiting since / answered)
  desc     the case, in the user's words ("" if none)
"""

import io
import re
import unicodedata
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
W = 1600
PAD = 56
BG = (8, 8, 8)
GREEN = (235, 235, 235)  # the "ink": white on black
DIM = (135, 135, 135)
FAINT = (45, 45, 45)
# Black and white: urgency goes from bright white to dark grey.
COLORS = {"unclaimed": (255, 255, 255), "staff": (215, 215, 215), "user": (165, 165, 165), "paused": (105, 105, 105)}
TAGS = {"unclaimed": "SIN RECLAMAR", "staff": "ESPERA STAFF", "user": "ESPERA USUARIO", "paused": "PAUSADO"}
ORDER = ("unclaimed", "staff", "user", "paused")


def F(size: int, bold: bool = False):
    return ImageFont.truetype(str(FONTS / ("CourierPrime-Bold.ttf" if bold else "CourierPrime-Regular.ttf")), size)


def Clean(text: str, limit: int) -> str:
    """Only what the typewriter font has (Latin letters, digits, punctuation): no emoji or decorations."""
    T = unicodedata.normalize("NFKC", str(text or ""))
    T = "".join(C for C in T if C == " " or (C.isprintable() and ord(C) < 0x250))
    T = re.sub(r"\s+", " ", T).strip()
    return T if len(T) <= limit else T[: limit - 1].rstrip() + "…"


def Ago(since: datetime | None, now: datetime) -> str:
    return Dur((now - since).total_seconds()) if since else "--"


def Dur(seconds: float | None) -> str:
    if seconds is None:
        return "--"
    M = max(0, int(seconds)) // 60
    if M < 60:
        return f"{M}m"
    H, M = divmod(M, 60)
    if H < 24:
        return f"{H}h{M:02d}m"
    D, H = divmod(H, 24)
    return f"{D}d{H:02d}h"


def Wrap(text: str, width: int) -> tuple[str, str]:
    """First line (cut at a space) and the rest."""
    if len(text) <= width:
        return text, ""
    Cut = text.rfind(" ", 0, width + 1)
    Cut = Cut if Cut > width // 2 else width
    return text[:Cut].rstrip(), text[Cut:].strip()


def _bar(d: ImageDraw.ImageDraw, x: int, y: int, w: int, frac: float, color):
    Cells = 24
    Fill = round(Cells * max(0.0, min(1.0, frac)))
    Cw = w / Cells
    for I in range(Cells):
        d.rectangle([x + I * Cw + 1, y, x + (I + 1) * Cw - 2, y + 16], fill=color if I < Fill else FAINT)


def Draw(rows: list[dict], summary: dict, now: datetime, server: str = "EL SOTANO SOCIAL", more: int = 0) -> bytes:
    RowH = 58
    H = 500 + max(1, len(rows)) * RowH + (40 if more else 0) + 90
    Img = Image.new("RGB", (W, H), BG)
    D = ImageDraw.Draw(Img)
    Big, Mid, Small, Bold = F(40, True), F(24), F(19), F(24, True)

    # Frame and header
    D.rectangle([18, 18, W - 18, H - 18], outline=DIM, width=2)
    D.rectangle([26, 26, W - 26, H - 26], outline=FAINT, width=1)
    Y = PAD
    D.text((PAD, Y), f"{Clean(re.split(r'[|·]', server or '')[0], 30).upper()} // TERMINAL DE MODERACION", font=Small, fill=DIM)
    D.text((W - PAD, Y), now.strftime("%d/%m/%Y %H:%M UTC"), font=Small, fill=DIM, anchor="ra")
    Y += 34
    D.text((PAD, Y), "> TICKETS ACTIVOS", font=Big, fill=GREEN)
    D.text((W - PAD, Y + 10), "[ ACCESO: STAFF ]", font=Bold, fill=GREEN, anchor="ra")
    Y += 62
    D.line([PAD, Y, W - PAD, Y], fill=DIM, width=2)
    Y += 24

    # Summary
    Total = summary.get("total", 0)
    D.text((PAD, Y), f"TOTAL ABIERTOS: {Total:>3}", font=Bold, fill=GREEN)
    Avg = summary.get("avg_claim_seconds")
    D.text((W - PAD, Y), f"T. MEDIO HASTA RECLAMAR (7D): {Dur(Avg)}", font=Mid, fill=GREEN, anchor="ra")
    Y += 44
    ColW = (W - 2 * PAD) // 2
    for I, S in enumerate(ORDER):
        Cx, Cy = PAD + (I % 2) * ColW, Y + (I // 2) * 44
        N = (summary.get("by") or {}).get(S, 0)
        D.text((Cx, Cy - 4), f"{TAGS[S]:<15}{N:>3}", font=Mid, fill=COLORS[S])
        _bar(D, Cx + 300, Cy + 2, ColW - 340, N / Total if Total else 0, COLORS[S])
    Y += 2 * 44 + 10
    Oldest = summary.get("oldest_unclaimed")
    Panels = "  ".join(f"{Clean(P, 22).upper()}:{N}" for P, N in (summary.get("panels") or [])[:6])
    D.text((PAD, Y), f"TIPOS  {Panels}", font=Small, fill=DIM)
    Y += 30
    D.text((PAD, Y), f"MAYOR ESPERA SIN RECLAMAR: {Ago(Oldest, now) if Oldest else '--'}", font=Small, fill=COLORS['unclaimed'] if Oldest else DIM)
    Load = "  ".join(f"{Clean(Name, 16)}:{N}" for Name, N in (summary.get("load_names") or [])[:7])
    Y += 30
    D.text((PAD, Y), f"CARGA  {Load}" if Load else "CARGA  --", font=Small, fill=DIM)
    Y += 44

    # Table
    Cols = [(PAD, "ESTADO"), (PAD + 230, "CANAL"), (PAD + 520, "MOTIVO"), (PAD + 990, "USUARIO"), (PAD + 1200, "ASIGNADO"), (W - PAD, "TIEMPO")]
    D.rectangle([PAD - 10, Y - 6, W - PAD + 10, Y + 30], fill=FAINT)
    for X, Name in Cols:
        D.text((X, Y), Name, font=Small, fill=GREEN, anchor="ra" if Name == "TIEMPO" else "la")
    Y += 44
    if not rows:
        D.text((PAD, Y + 6), ">> SIN TICKETS ABIERTOS. TODO EN ORDEN.", font=Bold, fill=GREEN)
        Y += RowH
    for R in rows:
        C = COLORS.get(R["status"], GREEN)
        Tag = f" {TAGS[R['status']]} "
        if R["status"] == "unclaimed":
            Box = D.textbbox((Cols[0][0], Y), Tag, font=F(18, True))
            D.rectangle([Box[0] - 2, Box[1] - 4, Box[2] + 2, Box[3] + 4], fill=COLORS["unclaimed"])
            D.text((Cols[0][0], Y), Tag, font=F(18, True), fill=BG)
        else:
            D.text((Cols[0][0], Y), f"[{TAGS[R['status']]}]", font=F(18, True), fill=C)
        Ch = re.sub(r"^claimed-", "", str(R.get("channel") or "")).replace("soporte-general-", "soporte-")
        D.text((Cols[1][0], Y), "#" + Clean(Ch, 18), font=Mid, fill=GREEN)
        Why = Clean(R.get("desc"), 200) or f"({Clean(R.get('panel'), 20).lower() or 'sin motivo'})"
        First, Rest = Wrap(Why, 30)
        D.text((Cols[2][0], Y), First, font=Mid, fill=GREEN if R.get("desc") else DIM)
        D.text((Cols[3][0], Y), Clean(R.get("user"), 13), font=Mid, fill=GREEN)
        D.text((Cols[4][0], Y), Clean(R.get("claimer"), 13) or "---", font=Mid, fill=GREEN if R.get("claimer") else DIM)
        D.text((Cols[5][0], Y), Ago(R.get("since"), now), font=Bold, fill=C, anchor="ra")
        if Rest:  # the reason goes on underneath
            D.text((Cols[2][0], Y + 28), Clean(Rest, 44), font=Small, fill=DIM)
        Y += RowH
    if more:
        D.text((PAD, Y), f"... {more} MAS. LISTA COMPLETA: /ticket activos", font=Small, fill=DIM)
        Y += 40

    # Prompt line
    Y = max(Y + 20, H - 80)
    D.line([PAD, Y - 14, W - PAD, Y - 14], fill=FAINT, width=1)
    D.text((PAD, Y), "loji@sotano:~$ actualizando cada 15 min", font=Small, fill=DIM)
    D.rectangle([PAD + 470, Y + 2, PAD + 484, Y + 22], fill=GREEN)

    # Phosphor glow and scanlines
    Glow = Img.filter(ImageFilter.GaussianBlur(3))
    Img = Image.blend(Img, Glow, 0.35)
    Lines = Image.new("L", (W, H), 0)
    Ld = ImageDraw.Draw(Lines)
    for Yy in range(0, H, 4):
        Ld.line([0, Yy, W, Yy], fill=38)
    Img.paste((0, 0, 0), mask=Lines)
    Out = io.BytesIO()
    Img.save(Out, "PNG", optimize=True)
    return Out.getvalue()
