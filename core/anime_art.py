"""/horario anime: the week's streams as one decorated image (dark plum, gold details, a column per day)."""

import io
from datetime import datetime

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from core.anime import DAYS, Clocks, NextAt, Now
from core.gradient_art import BOLD, SEMI, Font

BG = (22, 12, 20)
CARD = (44, 26, 40)
CARD_EDGE = (92, 62, 82)
GOLD = (214, 186, 140)
TEXT = (245, 238, 242)
SOFT = (190, 172, 184)
ACCENTS = [(255, 95, 143), (91, 75, 255), (62, 230, 255), (0, 255, 163), (255, 154, 92), (143, 91, 255), (232, 176, 74)]


def Wrap(draw, text: str, font, width: int, lines: int = 2) -> list[str]:
    Words, Out, Line = text.split(), [], ""
    for W in Words:
        Try = f"{Line} {W}".strip()
        if draw.textlength(Try, font=font) <= width:
            Line = Try
        else:
            if Line:
                Out.append(Line)
            Line = W
        if len(Out) == lines:
            break
    if Line and len(Out) < lines:
        Out.append(Line)
    if len(Out) == lines and " ".join(Out) != text:
        while Out[-1] and draw.textlength(Out[-1] + "…", font=font) > width:
            Out[-1] = Out[-1][:-1]
        Out[-1] += "…"
    return Out


def Poster(data: bytes, size: tuple[int, int], radius: int) -> Image.Image | None:
    try:
        Img = ImageOps.fit(Image.open(io.BytesIO(data)).convert("RGB"), size, Image.LANCZOS)
    except Exception:
        return None
    Mask = Image.new("L", size, 0)
    ImageDraw.Draw(Mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255)
    Img.putalpha(Mask)
    return Img


def Schedule(shows: list[dict], server: str, names: dict[int, str], covers: dict[str, bytes] | None = None,
             utc_offset: int = 0, now: datetime | None = None, scale: int = 2) -> bytes:
    """shows: {_id, title, day, hour, minute, streamer, episode, total}. Monday to Friday, plus the weekend if it has shows.
    Each card: the cover (if any), the server's time, and the same airing in Spain, Colombia, Mexico and Argentina."""
    covers = covers or {}
    now = now or Now()
    Days = list(range(5)) + [D for D in (5, 6) if any(S["day"] == D for S in shows)]
    Col, Gap, Pad, Head = 300 * scale, 16 * scale, 40 * scale, 150 * scale
    CardH = 206 * scale
    PW, PH = 80 * scale, 112 * scale
    ByDay = {D: sorted((S for S in shows if S["day"] == D), key=lambda S: (S["hour"], S["minute"])) for D in Days}
    Rows = max([len(V) for V in ByDay.values()] + [1])
    W = Pad * 2 + Col * len(Days) + Gap * (len(Days) - 1)
    H = Head + 70 * scale + Rows * (CardH + Gap) + Pad
    Canvas = Image.new("RGB", (W, H), BG)
    Glow = Image.new("RGB", (W, H), BG)
    ImageDraw.Draw(Glow).ellipse((W * 0.1, -H * 0.4, W * 0.9, H * 0.45), fill=(70, 26, 54))
    Canvas = Image.blend(Canvas, Glow.filter(ImageFilter.GaussianBlur(140 * scale)), 0.9).convert("RGBA")
    D = ImageDraw.Draw(Canvas)
    TitleF, SubF, DayF = Font(BOLD, 46 * scale), Font(SEMI, 18 * scale), Font(BOLD, 22 * scale)
    TimeF, ShowF, SmallF = Font(BOLD, 26 * scale), Font(BOLD, 19 * scale), Font(SEMI, 14 * scale)
    CodeF, ZoneF = Font(BOLD, 13 * scale), Font(SEMI, 15 * scale)
    Sign = "+" if utc_offset >= 0 else "-"
    D.text((Pad, Pad), "HORARIO DE ANIME", font=TitleF, fill=GOLD)
    D.text((Pad + 2 * scale, Pad + 58 * scale), f"{server} · hora del servidor (UTC{Sign}{abs(utc_offset)}) · ES · CO · MX · AR".upper(),
           font=SubF, fill=SOFT)
    D.line((Pad, Head - 18 * scale, W - Pad, Head - 18 * scale), fill=(120, 92, 70), width=2 * scale)
    for I, Day in enumerate(Days):
        X = Pad + I * (Col + Gap)
        D.text((X + Col / 2, Head + 18 * scale), DAYS[Day].upper(), font=DayF, fill=TEXT, anchor="mm")
        D.line((X + Col * 0.3, Head + 38 * scale, X + Col * 0.7, Head + 38 * scale), fill=GOLD, width=2 * scale)
        Shows = ByDay[Day]
        if not Shows:
            Y = Head + 70 * scale
            D.rounded_rectangle((X, Y, X + Col, Y + CardH), radius=18 * scale, outline=(60, 40, 55), width=2 * scale)
            D.text((X + Col / 2, Y + CardH / 2), "Sin transmisión", font=SmallF, fill=(130, 110, 125), anchor="mm")
            continue
        for J, S in enumerate(Shows):
            Y = Head + 70 * scale + J * (CardH + Gap)
            Accent = ACCENTS[(Day + J) % len(ACCENTS)]
            D.rounded_rectangle((X, Y, X + Col, Y + CardH), radius=18 * scale, fill=CARD, outline=CARD_EDGE, width=2 * scale)
            D.rounded_rectangle((X, Y, X + 8 * scale, Y + CardH), radius=4 * scale, fill=Accent)
            Cover = Poster(covers[S["_id"]], (PW, PH), 10 * scale) if S.get("_id") in covers else None
            TX = X + 24 * scale
            if Cover:
                Canvas.alpha_composite(Cover, (int(TX), int(Y + 16 * scale)))
                TX += PW + 14 * scale
            Right = X + Col - 18 * scale
            D.text((TX, Y + 32 * scale), f"{S['hour']:02d}:{S['minute']:02d}", font=TimeF, fill=Accent, anchor="lm")
            for K, Line in enumerate(Wrap(D, S["title"], ShowF, Right - TX)):
                D.text((TX, Y + 64 * scale + K * 23 * scale), Line, font=ShowF, fill=TEXT, anchor="lm")
            Ep = int(S.get("episode") or 1)
            Total = S.get("total")
            Who = names.get(S.get("streamer") or 0, "Sin encargado")
            EpText = f"EP {Ep}" + (f"/{Total}" if Total else "")
            D.text((TX, Y + 112 * scale), EpText, font=SmallF, fill=GOLD, anchor="lm")
            Name = Who
            while Name and D.textlength(Name, font=SmallF) > Right - TX:
                Name = Name[:-1]
            D.text((TX, Y + 132 * scale) if Cover else (TX + D.textlength(EpText + "   ", font=SmallF), Y + 112 * scale),
                   Name if Name == Who else Name[:-1] + "…", font=SmallF, fill=SOFT, anchor="lm")
            if Total:
                Left, Bar = Right - 64 * scale, Right
                Done = min(1.0, (Ep - 1) / max(1, int(Total)))
                D.rounded_rectangle((Left, Y + 27 * scale, Bar, Y + 37 * scale), radius=5 * scale, fill=(70, 50, 66))
                if Done > 0:
                    D.rounded_rectangle((Left, Y + 27 * scale, Left + (Bar - Left) * Done, Y + 37 * scale), radius=5 * scale, fill=Accent)
            # The same airing in each country (two per row).
            ZY = Y + 154 * scale
            D.line((X + 24 * scale, ZY, Right, ZY), fill=(74, 50, 68), width=1 * scale)
            Half = (Right - (X + 24 * scale)) / 2
            for K, C in enumerate(Clocks(NextAt(S, now, utc_offset), utc_offset)):
                CX, CY = X + 24 * scale + (K % 2) * Half, ZY + 16 * scale + (K // 2) * 22 * scale
                D.text((CX, CY), C["code"], font=CodeF, fill=GOLD, anchor="lm")
                Txt = C["time"] + (f" {C['day']}" if C["shift"] else "")
                D.text((CX + 28 * scale, CY), Txt, font=ZoneF, fill=TEXT, anchor="lm")
    Out = io.BytesIO()
    Canvas.convert("RGB").save(Out, "PNG", optimize=True)
    return Out.getvalue()
