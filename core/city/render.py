"""
The city as one picture, for the Discord channel: the whole map in isometric with the same building sprites as the
website (core/city/sprites.py), by day or by night. Drawn at twice the size and scaled down, so the edges stay smooth.
"""

import io
import os
from datetime import datetime, timedelta, timezone

from PIL import Image, ImageDraw, ImageFont

from core.city import plan as P
from core.city import sprites as S

FONTS = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "fonts")
W, H = 1600, 1000
SS = 2  # supersampling
K = 8.4 * SS  # pixels per map unit along each axis
OX, OY = W * SS / 2, 150 * SS
BG = (13, 9, 10)

GROUND = {
    "hutongs": (64, 52, 44), "gulou": (52, 36, 66), "sanlitun": (70, 38, 54),
    "xicheng": (42, 56, 40), "dongcheng": (38, 54, 52), "fengtai": (46, 58, 36), "guomao": (36, 54, 46),
}


def IsNight(utc_offset: int, now: datetime | None = None) -> bool:
    """Night in the server's time zone: from 19:00 to 7:00, as on the website."""
    Hour = ((now or datetime.now(timezone.utc)).astimezone(timezone.utc) + timedelta(hours=utc_offset)).hour
    return Hour >= 19 or Hour < 7


_sheets: dict = {}
_cut: dict = {}


def Sprite(name: str, night: bool):
    """One sprite from the website's sheets, scaled to this picture (cached)."""
    Key = (name, night)
    if Key not in _cut:
        Kind = "night" if night else "day"
        if Kind not in _sheets:
            _sheets[Kind] = Image.open(os.path.join(S.OUT, f"{Kind}.png")).convert("RGBA")
        A = S.Atlas()
        x, y, w, h, ax, ay = A["sprites"][name]
        f = K / 10 * A["scale"]  # sprite px -> world px (10 per map unit) -> this picture
        Img = _sheets[Kind].crop((x, y, x + w, y + h)).resize((max(1, round(w * f)), max(1, round(h * f))), Image.LANCZOS)
        _cut[Key] = (Img, ax * f, ay * f)
    return _cut[Key]


def Blit(img: Image.Image, name: str, u: float, v: float, night: bool):
    Spr, ax, ay = Sprite(name, night)
    x, y = Iso(u, v)
    img.alpha_composite(Spr, (round(x - ax), round(y - ay)))


def Font(size: int, bold=True):
    Name = "Inter-Bold.otf" if bold else "Inter-SemiBold.otf"
    try:
        return ImageFont.truetype(os.path.join(FONTS, Name), size * SS)
    except OSError:
        return ImageFont.truetype(os.path.join(FONTS, "DejaVuSans-Bold.ttf"), size * SS)


def Iso(u: float, v: float, z: float = 0) -> tuple[float, float]:
    return OX + (u - v) * K, OY + (u + v) * K / 2 - z * SS


def Shade(c, f):
    return tuple(max(0, min(255, int(x * f))) for x in c)


def Quad(d, x, y, w, h, color, z=0):
    d.polygon([Iso(x, y, z), Iso(x + w, y, z), Iso(x + w, y + h, z), Iso(x, y + h, z)], fill=color)


def Pill(d, center, text, font, gold=False):
    x, y = center
    L, T, Rt, Bm = d.textbbox((0, 0), text, font=font)
    w, h = Rt - L + 18 * SS, Bm - T + 10 * SS
    d.rounded_rectangle([x - w / 2, y - h / 2, x + w / 2, y + h / 2], radius=8 * SS,
                        fill=(60, 38, 10) if gold else (12, 8, 9), outline=(242, 193, 78) if gold else (90, 76, 72), width=SS)
    d.text((x, y), text, font=font, fill=(255, 224, 138) if gold else (246, 238, 233), anchor="mm")


def Draw(owned: set[str], title: str = "Beijing del Sótano", night: bool = False) -> bytes:
    """owned: ids of the plots that have an owner. Returns a PNG."""
    Img = Image.new("RGBA", (W * SS, H * SS), (9, 8, 14, 255) if night else BG + (255,))
    d = ImageDraw.Draw(Img)
    r3 = P.RING3
    Quad(d, r3[0] - 1, r3[1] - 1, r3[2] + 2, r3[3] + 2, (21, 19, 31) if night else (36, 26, 28))
    for Plot in P.Plots():  # barrio ground
        Quad(d, Plot["x"] - 0.5, Plot["y"] - 0.5, Plot["size"] + 1, Plot["size"] + 1,
             Shade(GROUND[Plot["barrio"]], 0.55 if night else 1))
    Road = (44, 42, 56) if night else (74, 63, 69)
    for Rc in [*P.RingRoads(P.RING2), *P.RingRoads(P.RING3)]:
        Quad(d, *Rc, Road)
    for Rc in (P.AXIS, P.EAST_WEST):  # clipped to the 3rd ring
        x, y, w, h = Rc
        x0, y0 = max(x, r3[0] - 1), max(y, r3[1] - 1)
        x1, y1 = min(x + w, r3[0] + r3[2] + 1), min(y + h, r3[1] + r3[3] + 1)
        Quad(d, x0, y0, x1 - x0, y1 - y0, Road)
    # Everything that stands up, back to front, in the same order as the website.
    Things = [(x + w + y + h, L["sprite"], x, y) for L in S.Landmarks() for x, y, w, h in [L["rect"]]]
    Things += [(Plot["x"] + Plot["y"] + 2 * Plot["size"], S.SpriteFor(Plot, Plot["id"] in owned), Plot["x"], Plot["y"])
               for Plot in P.Plots()]
    Things.sort(key=lambda T: T[0])
    for _, Name, u, v in Things:
        Blit(Img, Name, u, v, night)
    d = ImageDraw.Draw(Img)
    # Labels
    Small = Font(13)
    Labels = {"gulou": (38, 14), "sanlitun": (84, 14), "xicheng": (14, 42), "dongcheng": (86, 42),
              "fengtai": (28, 88), "guomao": (72, 88), "hutongs": (31, 66)}
    for B, (u, v) in Labels.items():
        Pill(d, Iso(u, v, 26), P.BARRIOS[B]["name"], Small)
    Pill(d, Iso(50, 41, 46), "Ciudad Prohibida", Small, gold=True)
    Pill(d, Iso(50, 61.5, 14), "Plaza del Sótano", Small)
    # Header
    Total = len(P.Plots())
    Taken = sum(1 for Plot in P.Plots() if Plot["id"] in owned)
    d.text((48 * SS, 44 * SS), title, font=Font(40), fill=(246, 238, 233))
    d.text((48 * SS, 98 * SS), f"{Taken} de {Total} parcelas con dueño", font=Font(20, False), fill=(242, 193, 78))
    Tiny = Font(14, False)
    Counts = P.Counts()
    Mine = {B: 0 for B in P.MAP_BARRIOS}
    for Plot in P.Plots():
        if Plot["id"] in owned:
            Mine[Plot["barrio"]] += 1
    X0, Y0 = (W - 470) * SS, 44 * SS
    for i, B in enumerate(P.MAP_BARRIOS):
        cx, cy = X0 + (i % 2) * 235 * SS, Y0 + (i // 2) * 26 * SS
        d.rounded_rectangle([cx, cy + 3 * SS, cx + 12 * SS, cy + 15 * SS], radius=3 * SS, fill=Shade(GROUND[B], 2.2))
        d.text((cx + 20 * SS, cy), f"{P.BARRIOS[B]['name']}  {Mine[B]}/{Counts[B]}", font=Tiny, fill=(217, 201, 192))
    Img = Img.convert("RGB").resize((W, H), Image.LANCZOS)
    Out = io.BytesIO()
    Img.save(Out, "PNG", optimize=True)
    return Out.getvalue()
