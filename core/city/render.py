"""
The city as one picture, for the Discord channel: an isometric view of the whole map where owned plots have a house
and free ones show an empty lot. Drawn at twice the size and scaled down, so the edges stay smooth.
"""

import hashlib
import io
import os

from PIL import Image, ImageDraw, ImageFont

from core.city import plan as P

FONTS = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "fonts")
W, H = 1600, 1000
SS = 2  # supersampling
K = 8.4 * SS  # pixels per map unit along each axis
OX, OY = W * SS / 2, 150 * SS
BG = (13, 9, 10)

ROOFS = {
    "xicheng": [(196, 92, 70), (120, 150, 92), (205, 160, 80)],
    "dongcheng": [(78, 140, 160), (196, 92, 70), (150, 120, 180)],
    "fengtai": [(205, 160, 80), (120, 150, 92), (196, 92, 70)],
    "guomao": [(78, 140, 160), (205, 160, 80), (90, 120, 170)],
}
GROUND = {
    "hutongs": (64, 52, 44), "gulou": (52, 36, 66), "sanlitun": (70, 38, 54),
    "xicheng": (42, 56, 40), "dongcheng": (38, 54, 52), "fengtai": (46, 58, 36), "guomao": (36, 54, 46),
}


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


def Box(d, x, y, w, h, z, color, top=None, base=0):
    """A box on (x, y, w, h) from `base` up to z pixels: the two front faces and the top."""
    b = base
    d.polygon([Iso(x + w, y, b), Iso(x + w, y + h, b), Iso(x + w, y + h, z), Iso(x + w, y, z)], fill=Shade(color, 0.78))
    d.polygon([Iso(x, y + h, b), Iso(x + w, y + h, b), Iso(x + w, y + h, z), Iso(x, y + h, z)], fill=Shade(color, 0.62))
    Quad(d, x, y, w, h, top or color, z)


def Roof(d, x, y, w, h, z, rise, color):
    """A hip roof: four slopes up to a short ridge."""
    a, b, c, e = Iso(x, y, z), Iso(x + w, y, z), Iso(x + w, y + h, z), Iso(x, y + h, z)
    m = min(w, h) / 2
    r1, r2 = Iso(x + m, y + m, z + rise), Iso(x + w - m, y + h - m, z + rise)
    if w >= h:
        r1, r2 = Iso(x + m, y + h / 2, z + rise), Iso(x + w - m, y + h / 2, z + rise)
        d.polygon([a, b, r2, r1], fill=Shade(color, 1.1))
        d.polygon([b, c, r2], fill=Shade(color, 0.8))
        d.polygon([e, c, r2, r1], fill=Shade(color, 0.66))
    else:
        r1, r2 = Iso(x + w / 2, y + m, z + rise), Iso(x + w / 2, y + h - m, z + rise)
        d.polygon([a, e, r2, r1], fill=Shade(color, 1.1))
        d.polygon([b, c, r2, r1], fill=Shade(color, 0.8))
        d.polygon([e, c, r2], fill=Shade(color, 0.66))


def Pick(plot_id: str, options: list):
    return options[int(hashlib.md5(plot_id.encode()).hexdigest(), 16) % len(options)]


def House(d, plot: dict):
    x, y, s, B = plot["x"], plot["y"], plot["size"], plot["barrio"]
    i = s * 0.14
    if B == "hutongs":  # siheyuan: grey walls around a courtyard, dark tiled roofs
        Box(d, x + i, y + i, s - 2 * i, s - 2 * i, 5, (150, 146, 140))
        Quad(d, x + s * 0.36, y + s * 0.36, s * 0.28, s * 0.28, (120, 150, 92), 5)
        for bx, by, bw, bh in [(x + i, y + i, s - 2 * i, s * 0.26), (x + i, y + s * 0.6, s - 2 * i, s * 0.26)]:
            Box(d, bx, by, bw, bh, 7, (170, 160, 150))
            Roof(d, bx, by, bw, bh, 7, 5, (62, 70, 82))
    elif B == "gulou":  # boosters: a modern glass block with a neon edge
        Box(d, x + i, y + i, s - 2 * i, s - 2 * i, 20, (150, 92, 220), top=(200, 140, 255))
        d.line([Iso(x + s - i, y + i, 20), Iso(x + s - i, y + s - i, 20), Iso(x + i, y + s - i, 20)], fill=(255, 220, 255), width=SS)
    elif B == "sanlitun":  # VIP villa with a pool
        Quad(d, x + s * 0.55, y + s * 0.08, s * 0.38, s * 0.3, (70, 170, 220))
        Box(d, x + i, y + s * 0.4, s - 2 * i, s * 0.48, 13, (240, 232, 224))
        Roof(d, x + i, y + s * 0.4, s - 2 * i, s * 0.48, 13, 6, (255, 95, 162))
    else:
        Box(d, x + i, y + i, s - 2 * i, s - 2 * i, 10, Pick(plot["id"], [(232, 220, 200), (222, 206, 186), (240, 232, 220)]))
        Roof(d, x + i, y + i, s - 2 * i, s - 2 * i, 10, 8, Pick(plot["id"][::-1], ROOFS.get(B, ROOFS["xicheng"])))


def Pill(d, center, text, font, gold=False):
    x, y = center
    L, T, Rt, Bm = d.textbbox((0, 0), text, font=font)
    w, h = Rt - L + 18 * SS, Bm - T + 10 * SS
    d.rounded_rectangle([x - w / 2, y - h / 2, x + w / 2, y + h / 2], radius=8 * SS,
                        fill=(60, 38, 10) if gold else (12, 8, 9), outline=(242, 193, 78) if gold else (90, 76, 72), width=SS)
    d.text((x, y), text, font=font, fill=(255, 224, 138) if gold else (246, 238, 233), anchor="mm")


def Draw(owned: set[str], title: str = "Beijing del Sótano") -> bytes:
    """owned: ids of the plots that have an owner. Returns a PNG."""
    Img = Image.new("RGB", (W * SS, H * SS), BG)
    d = ImageDraw.Draw(Img)
    r3 = P.RING3
    Quad(d, r3[0] - 1, r3[1] - 1, r3[2] + 2, r3[3] + 2, (36, 26, 28))
    for Plot in P.Plots():  # barrio ground
        Quad(d, Plot["x"] - 0.5, Plot["y"] - 0.5, Plot["size"] + 1, Plot["size"] + 1, GROUND[Plot["barrio"]])
    Road = (74, 63, 69)
    for Rc in [*P.RingRoads(P.RING2), *P.RingRoads(P.RING3)]:
        Quad(d, *Rc, Road)
    for Rc in (P.AXIS, P.EAST_WEST):  # clipped to the 3rd ring
        x, y, w, h = Rc
        x0, y0 = max(x, r3[0] - 1), max(y, r3[1] - 1)
        x1, y1 = min(x + w, r3[0] + r3[2] + 1), min(y + h, r3[1] + r3[3] + 1)
        Quad(d, x0, y0, x1 - x0, y1 - y0, Road)
    Quad(d, *P.LAKE, (31, 58, 42))
    for cx, cy, rx, ry in [(35, 38, 3.4, 5.6), (35.2, 48.6, 3, 3.8)]:
        Quad(d, cx - rx, cy - ry, rx * 2, ry * 2, (47, 120, 184))
    Quad(d, *P.PARK, (61, 107, 52))
    Quad(d, *P.SQUARE, (191, 178, 162))
    Quad(d, *P.MOAT, (47, 120, 184))
    Quad(d, *P.PALACE, (110, 28, 34))
    for Plot in P.Plots():  # lots
        x, y, s = Plot["x"], Plot["y"], Plot["size"]
        Quad(d, x, y, s, s, Shade(GROUND[Plot["barrio"]], 1.45) if Plot["id"] not in owned else Shade(GROUND[Plot["barrio"]], 1.2))
    # Everything that stands up, back to front.
    Things = []
    for Plot in P.Plots():
        if Plot["id"] in owned:
            Things.append((Plot["x"] + Plot["y"] + 2 * Plot["size"], "house", Plot))
        else:
            Things.append((Plot["x"] + Plot["y"] + 2 * Plot["size"], "sign", Plot))
    for x, y in P.TOWERS:
        Things.append((x + y + 6, "tower", (x, y)))
    for x, y in P.COUNCIL:
        Things.append((x + y + 4.2, "council", (x, y)))
    for Hall in [(46.5, 32.4, 7, 2.2, 14), (45.8, 36, 8.4, 2.4, 16), (45.5, 45.4, 9, 3, 18), (46.5, 42, 7, 2, 12), (46, 49.6, 8, 1.6, 10)]:
        Things.append((Hall[0] + Hall[1] + Hall[2] + Hall[3], "hall", Hall))
    for x, y in [(43, 30), (56, 30), (43, 51), (56, 51)]:
        Things.append((x + y + 2, "corner", (x, y)))
    Things.sort(key=lambda T: T[0])
    for _, Kind, What in Things:
        if Kind == "house":
            House(d, What)
        elif Kind == "sign":
            x, y, s = What["x"], What["y"], What["size"]
            Bx, By = Iso(x + s * 0.5, y + s * 0.5)
            d.line([(Bx, By), (Bx, By - 7 * SS)], fill=(120, 100, 80), width=SS)
            d.rectangle([Bx - 3 * SS, By - 10 * SS, Bx + 3 * SS, By - 6 * SS], fill=(242, 193, 78))
        elif Kind == "tower":
            x, y = What
            Box(d, x, y, 3, 3, 74, (127, 185, 217), top=(170, 210, 230))
            for f in range(8, 72, 9):
                d.line([Iso(x + 3, y, f), Iso(x + 3, y + 3, f)], fill=(70, 110, 140), width=SS)
            Box(d, x + 0.8, y + 0.8, 1.4, 1.4, 82, (242, 193, 78), base=74)
        elif Kind == "council":
            x, y = What
            Box(d, x, y, 2.1, 2.1, 8, (155, 28, 36))
            Roof(d, x, y, 2.1, 2.1, 8, 6, (242, 193, 78))
        elif Kind == "hall":
            x, y, w, h, z = What
            Box(d, x, y, w, h, z, (155, 28, 36))
            Roof(d, x - 0.3, y - 0.3, w + 0.6, h + 0.6, z, 5, (231, 180, 63))
        else:
            x, y = What
            Box(d, x - 0.3, y - 0.3, 1.6, 1.6, 18, (155, 28, 36))
            Roof(d, x - 0.5, y - 0.5, 2, 2, 18, 7, (231, 180, 63))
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
    Mine = {B: 0 for B in P.BARRIOS}
    for Plot in P.Plots():
        if Plot["id"] in owned:
            Mine[Plot["barrio"]] += 1
    X0, Y0 = (W - 470) * SS, 44 * SS
    for i, B in enumerate(P.BARRIOS):
        cx, cy = X0 + (i % 2) * 235 * SS, Y0 + (i // 2) * 26 * SS
        d.rounded_rectangle([cx, cy + 3 * SS, cx + 12 * SS, cy + 15 * SS], radius=3 * SS, fill=Shade(GROUND[B], 2.2))
        d.text((cx + 20 * SS, cy), f"{P.BARRIOS[B]['name']}  {Mine[B]}/{Counts[B]}", font=Tiny, fill=(217, 201, 192))
    Img = Img.resize((W, H), Image.LANCZOS)
    Out = io.BytesIO()
    Img.save(Out, "PNG", optimize=True)
    return Out.getvalue()
