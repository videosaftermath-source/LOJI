"""
Expedientes (/tareas expediente and the staff website): a task drawn as a classified paper document.

Formats: "clasificado" (access-level checkboxes and a boxed body), "incidente" (timed log), "proyecto" (title page),
"memo" (short typed memo) and "nota" (handwritten note on lined paper). Every one can be drawn whole or censored
(for people below its level): the text turns into black bars and an ACCESO DENEGADO stamp goes on top.
Claimed tasks get an EN CURSO stamp, finished ones COMPLETADO.

In the text, ||words|| become a black bar and ==words== a yellow highlight.
Pure drawing (PIL, no Discord) so it can be tested.
"""

import io
import random
import re
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
W, H = 1240, 1754
INK = (32, 31, 30)
BLUE = (34, 58, 140)
FORMATS = {
    "clasificado": ("🔐", "Documento clasificado"),
    "incidente": ("⚠️", "Informe de incidente"),
    "proyecto": ("🏛️", "Proyecto"),
    "memo": ("📄", "Memorándum"),
    "nota": ("📝", "Nota a mano"),
}
CLASSES = {"high": "Crítica", "medium": "Moderada", "low": "Leve"}
TOKEN = re.compile(r"(\|\|.+?\|\||==.+?==)")


def _font(name: str, size: int, weight: int | None = None):
    F = ImageFont.truetype(str(FONTS / name), size)
    if weight:
        try:
            F.set_variation_by_axes([weight])
        except Exception:
            pass
    return F


def TYPE(s): return _font("SpecialElite-Regular.ttf", s)
def MONO(s): return _font("CourierPrime-Regular.ttf", s)
def MONOB(s): return _font("CourierPrime-Bold.ttf", s)
def OSW(s, w=600): return _font("Oswald.ttf", s, w)
def HAND(s): return _font("Caveat.ttf", s, 500)
def MARK(s): return _font("PermanentMarker-Regular.ttf", s)


def Plain(text: str) -> str:
    """Without the ||bar|| and ==highlight== marks (for embeds and lists)."""
    return re.sub(r"\|\|(.+?)\|\|", "[censurado]", re.sub(r"==(.+?)==", r"\1", text or ""))


def _paper(seed: int, tone: int = 238, w: int = W, h: int = H, stains: bool = True) -> Image.Image:
    R = random.Random(seed)
    Base = Image.new("L", (w, h), tone)
    Noise = Image.effect_noise((w, h), 26).filter(ImageFilter.GaussianBlur(1.1))
    P = Image.blend(Base, Noise, 0.22)
    Big = Image.effect_noise((w // 8, h // 8), 60).resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(30))
    P = ImageChops.multiply(P.convert("RGB"), Image.merge("RGB", [Big.point(lambda v: 205 + v // 5)] * 3)).convert("L")
    V = Image.new("L", (w, h), 0)
    ImageDraw.Draw(V).rectangle([50, 50, w - 50, h - 50], fill=255)
    P = Image.composite(P, P.point(lambda x: int(x * .82)), V.filter(ImageFilter.GaussianBlur(70)))
    Img = ImageOps.colorize(P, (58, 55, 50), (247, 244, 237)).convert("RGB")
    if stains:
        for _ in range(2):
            X, Y, Rad = R.randint(100, w - 100), R.randint(200, h - 200), R.randint(60, 130)
            Ring = Image.new("L", (w, h), 0)
            ImageDraw.Draw(Ring).ellipse([X - Rad, Y - Rad, X + Rad, Y + Rad], outline=40, width=R.randint(5, 9))
            Img = Image.composite(Image.new("RGB", (w, h), (150, 120, 80)), Img, Ring.filter(ImageFilter.GaussianBlur(3)))
    return Img


def _emblem(icon: Image.Image | None, size: int) -> Image.Image:
    Out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    if icon is not None:
        Ic = icon.convert("RGBA").resize((size, size), Image.LANCZOS)
        G = ImageOps.autocontrast(ImageOps.grayscale(Ic)).point(lambda v: int(40 + v * 0.7))
        Ic = Image.merge("RGBA", [G, G, G, Ic.split()[3]])
        M = Image.new("L", (size, size), 0)
        ImageDraw.Draw(M).ellipse([0, 0, size - 1, size - 1], fill=255)
        Out.paste(Ic, (0, 0), M)
    ImageDraw.Draw(Out).ellipse([0, 0, size - 1, size - 1], outline=(30, 30, 30, 255), width=max(2, size // 40))
    return Out


def _wordmark(img: Image.Image, icon, x: int, y: int):
    D = ImageDraw.Draw(img)
    E = _emblem(icon, 130)
    img.paste(E, (x, y), E)
    D.text((x + 150, y - 4), "EL SÓTANO", font=OSW(74, 700), fill=INK)
    D.text((x + 154, y + 82), "SOCIAL", font=OSW(34, 500), fill=INK)


def _rich(d: ImageDraw.ImageDraw, x, y, text, fnt, width_px, line_h, ink=INK, bottom: int = H - 220, censor: bool = False) -> int:
    """Word-wrapped text with ||bars|| and ==highlights== (all bars when censored). Returns the next y."""
    Words = []
    for Part in TOKEN.split(text or ""):
        if not Part:
            continue
        Kind = "bar" if Part.startswith("||") else "hl" if Part.startswith("==") else "t"
        Body = Part[2:-2] if Kind != "t" else Part
        for Line_i, Line in enumerate(Body.split("\n")):
            if Line_i:
                Words.append(("\n", "nl"))
            for Wd in Line.split(" "):
                if Wd:
                    Words.append((Wd, "bar" if censor else Kind))
    Cx, Cy = x, y
    for Wd, Kind in Words:
        if Kind == "nl":
            Cx, Cy = x, Cy + line_h
            continue
        Ww = d.textlength(Wd + " ", font=fnt)
        if Cx + Ww > x + width_px and Cx > x:
            Cx, Cy = x, Cy + line_h
        if Cy + line_h > bottom:
            d.text((Cx, Cy), "[…]", font=fnt, fill=ink)
            return Cy + line_h
        if Kind == "bar":
            d.rectangle([Cx, Cy + 6, Cx + Ww - 8, Cy + line_h - 8], fill=(14, 14, 14))
        else:
            if Kind == "hl":
                d.rectangle([Cx - 3, Cy + 2, Cx + Ww - 4, Cy + line_h - 4], fill=(246, 196, 88))
            d.text((Cx, Cy), Wd, font=fnt, fill=ink)
        Cx += Ww
    return Cy + line_h


def _stamp(img: Image.Image, text: str, color, angle: float, at: tuple[float, float], size: int):
    F = OSW(size, 700)
    Tw = int(ImageDraw.Draw(img).textlength(text, font=F)) + 60
    Th = size + 50
    S = Image.new("RGBA", (Tw, Th), (0, 0, 0, 0))
    D = ImageDraw.Draw(S)
    D.rounded_rectangle([6, 6, Tw - 6, Th - 6], 14, outline=color + (255,), width=9)
    D.text((Tw // 2, Th // 2 - 4), text, font=F, fill=color + (255,), anchor="mm")
    Grain = Image.effect_noise((Tw, Th), 90).point(lambda v: 255 if v > 95 else 0)
    S.putalpha(ImageChops.multiply(S.split()[3], Grain).point(lambda v: int(v * .85)))
    S = S.rotate(angle, expand=True, resample=Image.BICUBIC)
    img.paste(S, (int(img.width * at[0] - S.width / 2), int(img.height * at[1] - S.height / 2)), S)


def _footer(d, level):
    d.line([(70, H - 150), (W - 70, H - 150)], fill=(110, 105, 100), width=2)
    d.text((W // 2, H - 116), "¡CONFIDENCIAL!", font=MONOB(36), fill=INK, anchor="mm")
    d.text((W // 2, H - 74), f"Este documento no puede compartirse con personal de nivel inferior a {level}.", font=MONO(23), fill=(70, 68, 66), anchor="mm")


def _status(img, t: dict, censored: bool):
    if censored:
        return _stamp(img, f"ACCESO DENEGADO · NIVEL {t.get('level', 1)}", (178, 30, 30), -12, (0.5, 0.55), 70)
    if t.get("status") == "done":
        _stamp(img, "COMPLETADO" + (f" · {t['done_at']}" if t.get("done_at") else ""), (176, 28, 28), -11, (0.64, 0.80), 72)
    elif t.get("status") == "claimed" and t.get("claimer"):
        _stamp(img, f"EN CURSO · {t['claimer']}"[:34], (40, 90, 170), -9, (0.66, 0.80), 62)


def _clasificado(t, icon, censored):
    Img = _paper(int(t.get("number", 1)) * 7 + 3)
    D = ImageDraw.Draw(Img)
    _wordmark(Img, icon, 70, 60)
    D.text((W - 70, 70), "Expediente", font=MONOB(30), fill=INK, anchor="ra")
    D.text((W - 70, 108), t["id"], font=TYPE(40), fill=INK, anchor="ra")
    D.text((70, 230), "Fecha:", font=MONOB(30), fill=INK)
    D.rectangle([180, 232, 400, 266], fill=(14, 14, 14))
    D.text((70, 300), "Nivel de acceso del documento:", font=MONOB(32), fill=INK)
    Cx = 70
    for L in range(1, 6):
        D.text((Cx, 352), f"Nivel {L}", font=MONOB(28), fill=INK)
        Cx += D.textlength(f"Nivel {L} ", font=MONOB(28))
        D.rectangle([Cx, 358, Cx + 26, 384], outline=INK, width=3)
        if L == int(t.get("level", 1)):
            D.line([(Cx - 6, 354), (Cx + 34, 390)], fill=INK, width=6)
            D.line([(Cx + 34, 352), (Cx - 4, 388)], fill=INK, width=6)
        Cx += 64
    Box = (70, 430, W - 70, H - 200)
    D.rectangle(Box, outline=INK, width=3)
    X, Y, Wpx = Box[0] + 34, Box[1] + 30, Box[2] - Box[0] - 68
    for K, V, Secret in (("Tarea", t["title"], False), ("Clase", t["class"], False), ("Departamento", t.get("dept") or "—", False),
                         ("Encargados", t.get("who") or "—", True), ("Fecha límite", t.get("deadline") or "—", True)):
        D.text((X, Y), f"{K}:", font=MONOB(30), fill=INK)
        if censored and Secret:
            D.rectangle([X + 260, Y + 6, X + 620, Y + 34], fill=(14, 14, 14))
        else:
            _rich(D, X + 260, Y, V, TYPE(31), Wpx - 260, 44, bottom=Box[3] - 20)
        Y += 46
    Y += 20
    for Title, Key in (("Procedimientos:", "procedure"), ("Descripción:", "text")):
        if not t.get(Key):
            continue
        D.text((X, Y), Title, font=MONOB(32), fill=INK)
        Y = _rich(D, X, Y + 46, t[Key], TYPE(30), Wpx, 44, bottom=Box[3] - 30, censor=censored) + 24
    if t.get("note") and not censored and Y < Box[3] - 200:
        Y = _rich(D, X + 10, Y + 20, t["note"], HAND(48), Wpx - 20, 54, ink=BLUE, bottom=Box[3] - 90)
        D.text((Box[2] - 60, min(Y + 20, Box[3] - 80)), "— " + t.get("by", ""), font=HAND(58), fill=BLUE, anchor="ra")
    _footer(D, t.get("level", 1))
    _status(Img, t, censored)
    return Img


def _incidente(t, icon, censored):
    Img = _paper(int(t.get("number", 1)) * 7 + 5, stains=False)
    D = ImageDraw.Draw(Img)
    D.text((70, 70), f"Informe de incidente {t['id']}", font=MONO(44), fill=INK)
    Y = _rich(D, 70, 130, "Asunto: " + t["title"], MONO(28), W - 140, 38)
    Y = _rich(D, 70, Y + 10, t.get("text", ""), MONO(28), W - 140, 38, bottom=H - 600, censor=censored) + 30
    for Entry in (t.get("log") or [])[-14:]:
        if Y > H - 330:
            break
        D.text((70, Y), Entry.get("at", ""), font=MONO(28), fill=INK)
        Y = _rich(D, 190, Y, "— " + Entry.get("text", ""), MONO(28), W - 270, 38, bottom=H - 300, censor=censored) + 18
    if not t.get("log"):
        D.text((70, Y), "(Sin entradas todavía. Añádelas con /tareas registro.)", font=MONO(26), fill=(100, 98, 95))
        Y += 50
    if t.get("note") and not censored and Y < H - 420:
        D.text((70, Y + 10), "-" * 60, font=MONO(28), fill=(90, 88, 85))
        D.text((70, Y + 60), "Notas relacionadas:", font=MONO(28), fill=INK)
        Y = _rich(D, 70, Y + 110, t["note"], MONO(28), W - 140, 38, bottom=H - 300)
    D.text((W - 110, min(Y + 60, H - 220)), "— " + t.get("by", ""), font=HAND(60), fill=BLUE, anchor="ra")
    _status(Img, t, censored)
    return Img


def _centered(D, y, text, fnt, width, line_h, censor=False) -> int:
    Lines, Cur = [], ""
    for Wd in Plain(text).split():
        if D.textlength((Cur + " " + Wd).strip(), font=fnt) > width:
            Lines.append(Cur); Cur = Wd
        else:
            Cur = (Cur + " " + Wd).strip()
    if Cur:
        Lines.append(Cur)
    for L in Lines:
        if censor:
            Wd = D.textlength(L, font=fnt)
            D.rectangle([W / 2 - Wd / 2, y - line_h / 2 + 6, W / 2 + Wd / 2, y + line_h / 2 - 8], fill=(14, 14, 14))
        else:
            D.text((W // 2, y), L, font=fnt, fill=INK, anchor="mm")
        y += line_h
    return y


def _proyecto(t, icon, censored):
    Img = _paper(int(t.get("number", 1)) * 7 + 11)
    D = ImageDraw.Draw(Img)
    Y = _centered(D, 120, "PROYECTO: " + Plain(t["title"]).upper(), MONO(50), W - 160, 62)
    Y = _centered(D, Y + 10, f"por {t.get('by', '')}" + (f" · {t['dept']}" if t.get("dept") else ""), MONO(32), W - 200, 44)
    E = _emblem(icon, 230)
    Img.paste(E, (W // 2 - 115, Y + 30), E)
    Y += 320
    if t.get("procedure"):
        Y = _rich(D, 150, Y, t["procedure"], MONO(31), W - 300, 44, bottom=H - 500, censor=censored) + 20
    D.line([(150, Y), (W - 150, Y)], fill=INK, width=2)
    Y = _rich(D, 150, Y + 40, t.get("text", ""), MONO(31), W - 300, 44, bottom=H - 500, censor=censored) + 30
    Rows = [("Clase", t["class"]), ("Encargados", t.get("who") or "—"), ("Fecha límite", t.get("deadline") or "—")]
    if Y < H - 500:
        D.rectangle([140, Y, W - 140, Y + 60 + 48 * len(Rows)], fill=(205, 202, 196))
        for I, (K, V) in enumerate(Rows):
            D.text((180, Y + 30 + I * 48), f"– {K}:", font=MONO(28), fill=INK)
            _rich(D, 200 + D.textlength(f"– {K}: ", font=MONO(28)), Y + 30 + I * 48, V, MONO(28), W - 560, 40, censor=censored and K != "Clase")
        Y += 90 + 48 * len(Rows)
    if t.get("note") and not censored and Y < H - 330:
        _rich(D, 160, Y + 10, t["note"], HAND(46), W - 320, 52, ink=BLUE, bottom=H - 230)
    _footer(D, t.get("level", 1))
    _status(Img, t, censored)
    return Img


def _memo(t, icon, censored):
    Img = _paper(int(t.get("number", 1)) * 7 + 13)
    D = ImageDraw.Draw(Img)
    _wordmark(Img, icon, 70, 60)
    D.text((W - 70, 90), "MEMORÁNDUM", font=OSW(48, 700), fill=INK, anchor="ra")
    Y = 260
    for K, V in (("Para", t.get("who") or t.get("dept") or "Staff"), ("De", t.get("by", "")), ("Asunto", t["title"]), ("Fecha límite", t.get("deadline") or "—")):
        D.text((70, Y), f"{K}:", font=MONOB(32), fill=INK)
        _rich(D, 330, Y, V, TYPE(32), W - 400, 44, censor=censored and K in ("Para", "Fecha límite"))
        Y += 52
    D.line([(70, Y + 10), (W - 70, Y + 10)], fill=INK, width=3)
    Y = _rich(D, 70, Y + 50, t.get("text", ""), TYPE(32), W - 140, 48, bottom=H - 330, censor=censored) + 30
    if t.get("procedure"):
        Y = _rich(D, 70, Y, t["procedure"], TYPE(30), W - 140, 44, bottom=H - 330, censor=censored) + 30
    if t.get("note") and not censored:
        Y = _rich(D, 90, Y + 10, t["note"], HAND(48), W - 180, 54, ink=BLUE, bottom=H - 260)
    D.text((W - 110, min(Y + 40, H - 230)), "— " + t.get("by", ""), font=HAND(60), fill=BLUE, anchor="ra")
    _footer(D, t.get("level", 1))
    _status(Img, t, censored)
    return Img


def _nota(t, icon, censored):
    w, h = 1100, 1100
    Img = _paper(int(t.get("number", 1)) * 7 + 9, tone=246, w=w, h=h, stains=False)
    D = ImageDraw.Draw(Img)
    for Yy in range(140, h, 62):
        D.line([(0, Yy), (w, Yy)], fill=(150, 170, 205), width=2)
    D.line([(110, 0), (110, h)], fill=(215, 120, 120), width=3)
    Cr = Image.new("L", (w, h), 128)
    Dc = ImageDraw.Draw(Cr)
    R = random.Random(int(t.get("number", 1)))
    for _ in range(26):
        X0, Y0 = R.randint(-200, w), R.randint(-200, h)
        Dc.line([(X0, Y0), (X0 + R.randint(-500, 500), Y0 + R.randint(200, 700))], fill=R.choice([95, 165]), width=R.randint(2, 5))
    Img = ImageChops.overlay(Img, Image.merge("RGB", [Cr.filter(ImageFilter.GaussianBlur(5))] * 3))
    D = ImageDraw.Draw(Img)
    Text = t.get("note") or t.get("text") or t["title"]
    _rich(D, 150, 110, Text, MARK(70), w - 230, 124, ink=(60, 60, 66), bottom=h - 180, censor=censored)
    D.text((w - 90, h - 120), "— " + t.get("by", ""), font=MARK(60), fill=(60, 60, 66), anchor="ra")
    if censored:
        _stamp(Img, f"NIVEL {t.get('level', 1)}", (178, 30, 30), -12, (0.5, 0.5), 80)
    elif t.get("status") == "done":
        _stamp(Img, "HECHO", (176, 28, 28), -12, (0.7, 0.75), 80)
    return Img.rotate(-3, expand=True, fillcolor=(30, 30, 30))


DRAW = {"clasificado": _clasificado, "incidente": _incidente, "proyecto": _proyecto, "memo": _memo, "nota": _nota}


def Draw(t: dict, censored: bool = False, icon_bytes: bytes | None = None, scale: float = 0.7) -> bytes:
    """The document as PNG. t: id, number, title, text, class, level, dept, who, deadline, by, procedure, note,
    log [{at, text}], status (open/claimed/done), claimer, done_at, format."""
    Icon = None
    if icon_bytes:
        try:
            Icon = Image.open(io.BytesIO(icon_bytes))
        except Exception:
            Icon = None
    Img = DRAW.get(t.get("format") or "clasificado", _clasificado)(t, Icon, censored)
    if scale != 1:
        Img = Img.resize((int(Img.width * scale), int(Img.height * scale)), Image.LANCZOS)
    Out = io.BytesIO()
    Img.convert("RGB").save(Out, "PNG", optimize=True)
    return Out.getvalue()
