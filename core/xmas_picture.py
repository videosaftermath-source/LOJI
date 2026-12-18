"""
A picture of someone's Christmas tree as the website draws it (web/src/pages/xmas/draw.js), for /arbol ver.

The tree, skirts, lights, ornaments and stars come from the artist's kit in web/src/pages/xmas/kit; the gift boxes
are painted here pixel by pixel the same way the website paints them. The ornaments follow the same seeded order as
the website, so a tree looks the same in both places.
"""

import io
import math
import os

from PIL import Image, ImageDraw

KIT = os.path.join(os.path.dirname(__file__), "..", "web", "src", "pages", "xmas", "kit")
W, H, OY = 256, 284, 10
STARS = {"dorada": 0, "plata": 1, "roja": 2, "rosa": 3}
LIGHT_W, LIGHT_H, LIGHT_X, LIGHT_Y = 144, 192, 48, 16


def Grid(xs, ys):
    return [(x, y) for y in ys for x in xs]


ROUND12 = [(17, 0), (49, 0), (81, 0), (1, 16), (33, 16), (65, 16), (17, 32), (49, 32), (81, 32), (1, 48), (33, 48), (65, 48)]
SETS = {
    "lisas": ("balls1", ROUND12, 16, 16),
    "rayas": ("balls2", ROUND12, 16, 16),
    "nordicas": ("balls3", [(0, 15), (32, 15), (64, 15), (16, 31), (48, 31), (80, 31), (0, 47), (32, 47), (64, 47)], 16, 16),
    "zigzag": ("balls4", [(0, 16), (32, 16), (64, 16), (16, 32), (48, 32), (80, 32), (0, 48), (32, 48), (64, 48)], 16, 16),
    "cruces": ("balls5", [(0, 16), (32, 16), (64, 16), (16, 32), (48, 32), (80, 32)], 16, 16),
    "gotas": ("balls6", Grid([2, 18, 34, 50, 66, 82], [16, 32, 48]), 12, 15),
    "estrellas": ("balls7", Grid([16, 32, 48, 64, 80], [16, 32]), 15, 16),
    "mini": ("balls8", Grid([1, 9, 17, 25, 33, 41], [0, 8]), 7, 7),
    "ramitas": ("twigs", [(1, 2), (17, 2), (1, 18), (17, 18)], 13, 12),
}
MIX = ["lisas", "rayas", "nordicas", "zigzag", "cruces", "gotas", "estrellas"]
SPOTS = [(124, 40), (124, 63), (101, 69), (125, 86), (157, 94), (106, 99), (124, 114), (151, 120), (105, 127), (74, 128),
         (131, 136), (84, 152), (116, 154), (178, 154), (146, 158), (99, 170), (128, 174), (150, 182), (80, 184), (111, 190),
         (171, 196), (133, 198), (92, 204)]
SMALL = [(112, 50), (138, 76), (88, 112), (164, 138), (62, 168), (168, 172), (120, 206), (140, 102)]
SLOTS = [(128, 280), (94, 278), (162, 278), (62, 273), (194, 273), (111, 268), (145, 268), (78, 263), (178, 263), (34, 281), (222, 281)]

_IMAGES: dict[str, Image.Image] = {}


def Kit(name: str) -> Image.Image:
    if name not in _IMAGES:
        _IMAGES[name] = Image.open(os.path.join(KIT, f"{name}.png")).convert("RGBA")
    return _IMAGES[name]


# ---------------- the website's seeded numbers (same results as draw.js) ----------------

M32 = 0xFFFFFFFF


def Hash(text: str) -> int:
    h = 2166136261
    for ch in text.encode("utf-16-le").decode("utf-16-le"):
        h ^= ord(ch)
        h = (h * 16777619) & M32
    return h


def Rand(seed: int):
    state = [seed & M32]

    def Next() -> float:
        state[0] = (state[0] + 0x6D2B79F5) & M32
        t = state[0]
        t = ((t ^ (t >> 15)) * (t | 1)) & M32
        t = (t ^ ((t + (((t ^ (t >> 7)) * (t | 61)) & M32)) & M32)) & M32
        return ((t ^ (t >> 14)) & M32) / 4294967296

    return Next


# ---------------- colour ----------------

def Rgb(hex_: str) -> tuple[int, int, int]:
    h = hex_.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def Mix(c, t, k):
    return tuple(max(0, min(255, round(v + (t[i] - v) * k))) for i, v in enumerate(c))


def Ramp(hex_: str) -> list[tuple]:
    B = Rgb(hex_)
    return [Mix(B, (6, 8, 22), 0.6), Mix(B, (6, 8, 22), 0.3), B, Mix(B, (255, 244, 214), 0.16), Mix(B, (255, 244, 214), 0.36)]


GOLD = [Rgb(c) for c in ("#4a3818", "#86672e", "#b8924a", "#dcbb72", "#f3dfa4")]
RED = [Rgb(c) for c in ("#3a0707", "#5e0b0b", "#82181a", "#a32a2a", "#c25050")]
LIGHT_PAPERS = {"plata", "rosa", "mostaza"}


def Ribbon(color: str):
    return RED if color in LIGHT_PAPERS else GOLD


def Accent(color: str):
    return Rgb("#6e1414" if color in LIGHT_PAPERS else "#ddd0b0")


# ---------------- gift boxes ----------------

SHAPES = {
    "cubo": dict(bw=20, bh=15, lh=5, rib=4, round=False),
    "alta": dict(bw=14, bh=22, lh=5, rib=3, round=False),
    "plana": dict(bw=28, bh=8, lh=4, rib=4, round=False),
    "sombrerera": dict(bw=22, bh=13, lh=6, rib=3, round=True),
}
BOW = [".aaa...aaa.", "adcca.accda", "adcbbabbcda", ".aabbcbbaa."]


def Pattern(wrap: str, x: int, y: int):
    if wrap == "brillante":
        d = (x + y) % 23
        return 1 if d in (3, 4) else 2 if d == 5 else 0
    if wrap == "rayas":
        return -1 if y % 3 == 0 else 0
    if wrap == "nordico":
        r, m = y % 7, x % 4
        return "A" if (r == 2 and m == 0) or (r == 3 and m in (1, 3)) or (r == 4 and m == 2) else -1 if r == 6 else 0
    if wrap == "cruces":
        sx, sy = (x + (y // 6 % 2) * 3) % 6, y % 6
        return "A" if (sx == 2 and 1 <= sy <= 3) or (sy == 2 and 1 <= sx <= 3) else 0
    if wrap == "lunares":
        sx = (x + (y // 4 % 2) * 2) % 4
        return 2 if sx == 1 and y % 4 == 1 else 0
    if wrap == "escoces":
        a, b = x % 6 < 2, y % 6 < 2
        return -2 if a and b else -1 if a or b else 1 if x % 6 == 4 or y % 6 == 4 else 0
    if wrap == "copos":
        sx, sy = (x + (y // 7 % 2) * 3) % 7, y % 7
        return "A" if sx == 3 and sy == 3 else 1 if abs(sx - 3) == 1 and abs(sy - 3) == 1 else 0
    return 0


class Pix:
    def __init__(self, w: int, h: int):
        self.im = Image.new("RGBA", (w, h))
        self.px = self.im.load()
        self.w, self.h = w, h

    def Set(self, x, y, c, a=255):
        x, y = round(x), round(y)
        if not (0 <= x < self.w and 0 <= y < self.h) or c is None:
            return
        Old = self.px[x, y]
        if a < 255 and Old[3]:
            k = a / 255
            self.px[x, y] = tuple(round(Old[i] + (c[i] - Old[i]) * k) for i in range(3)) + (Old[3],)
            return
        self.px[x, y] = (*c[:3], a)


def Paper(p, P, wrap, accent, X, Y, x, y, tone):
    t = Pattern(wrap, x, y)
    if t == "A":
        return p.Set(X, Y, tuple(round(v * 0.7 + P[1][i] * 0.3) for i, v in enumerate(accent)) if tone <= 1 else accent)
    p.Set(X, Y, P[max(1, min(4, tone + t))])


def PaintLid(p, s, P, R, wrap, accent, lw, lx, ly, aside):
    lh, rib = s["lh"], s["rib"]
    rx = (lw - rib) // 2
    cut = [4, 2, 1] if s["round"] else [1]

    def Inside(x, y):
        return 0 <= x < lw and 0 <= y < lh and not (y < len(cut) and (x < cut[y] or x > lw - 1 - cut[y]))

    for y in range(lh):
        for x in range(lw):
            if not Inside(x, y):
                continue
            X, Y = lx + x, ly + y
            ribbon = not s["round"] and rx <= x < rx + rib
            edge = not Inside(x - 1, y) or not Inside(x + 1, y) or not Inside(x, y - 1) or y == lh - 1
            if edge:
                p.Set(X, Y, R[0] if ribbon and y != lh - 1 else P[0])
                continue
            if ribbon:
                p.Set(X, Y, R[4 if x == rx else 2 if x == rx + rib - 1 else 3])
            else:
                tone = 2 if s["round"] and y == lh - 2 else 4 if not Inside(x, y - 2) and x < lw - 5 else 2 if x >= lw - 4 else 3
                Paper(p, P, wrap, accent, X, Y, x, y + 3, tone)
    if aside:
        return
    bx, by = lx + (lw - len(BOW[0])) // 2, ly - len(BOW) + 1
    for y, row in enumerate(BOW):
        for x, c in enumerate(row):
            if c != ".":
                p.Set(bx + x, by + y, R["abcd".index(c)])


def PaintBox(p, box, P, R, ox, oy, lift=0):
    s = SHAPES.get(box.get("shape"), SHAPES["cubo"])
    bw, bh, rib = s["bw"], s["bh"], s["rib"]
    wrap, accent = box.get("wrap"), Accent(box.get("color"))
    top, rx, band, opened = oy - bh, (bw - rib) // 2, bh // 2 - 1, lift != 0

    def Inside(x, y):
        if y < 0:
            return True
        if not (0 <= x < bw and y < bh):
            return False
        return not (s["round"] and ((y == bh - 1 and (x < 2 or x > bw - 3)) or (y == bh - 2 and (x < 1 or x > bw - 2))))

    for y in range(bh):
        for x in range(bw):
            if not Inside(x, y):
                continue
            X, Y = ox + x, top + y
            ribbon = band <= y < band + 3 if s["round"] else rx <= x < rx + rib
            edge = not Inside(x - 1, y) or not Inside(x + 1, y) or not Inside(x, y + 1)
            if edge:
                p.Set(X, Y, R[0] if ribbon and not s["round"] else P[0])
                continue
            side, shade = x >= bw - 4, y <= 1 and not opened
            if ribbon:
                k = y - band if s["round"] else x - rx
                rt = [3, 2, 1][k] if s["round"] else 3 if k == 0 else 1 if k == rib - 1 else 2
                p.Set(X, Y, R[max(1, rt - (1 if side else 0) - (1 if shade else 0))])
            else:
                Paper(p, P, wrap, accent, X, Y, x, y, 1 if shade or side else 3 if x == 1 else 2)
    if opened:
        Inner = tuple(round(v * 0.5) for v in P[0])
        for x in range(1, bw - 1):
            p.Set(ox + x, top, P[0])
            p.Set(ox + x, top + 1, Inner)
            p.Set(ox + x, top + 2, Inner)
        for x in range(2, bw - 2):
            p.Set(ox + x, top + 1, Rgb("#f3dfa4"), 210 if x % 3 == 0 else 120)
    lw = bw + 2
    if lift == "off":
        PaintLid(p, s, P, R, wrap, accent, lw, ox - round(lw * 0.7), oy - s["lh"], True)
    else:
        PaintLid(p, s, P, R, wrap, accent, lw, ox - 1 + (2 if opened else 0), top - s["lh"] - (lift or 0), False)


def BoxSize(shape):
    s = SHAPES.get(shape, SHAPES["cubo"])
    return s["bw"] + 2, s["bh"] + s["lh"] + len(BOW) - 1


def Gift(box: dict, colors: dict, opened: bool = False) -> Image.Image:
    P, R = Ramp(colors.get(box.get("color"), "#8a1b1b")), Ribbon(box.get("color"))
    w, h = BoxSize(box.get("shape"))
    if not opened:
        p = Pix(w, h)
        PaintBox(p, box, P, R, 1, h)
        return p.im
    p = Pix(64, 64)
    ox, oy = round((64 - w) / 2) + 1, 58
    key = f"{box.get('shape')}|{box.get('wrap')}|{box.get('color')}|3"
    rnd, bh = Rand(Hash(key)), SHAPES.get(box.get("shape"), SHAPES["cubo"])["bh"]
    for i in range(28):
        x = ox + 2 + math.floor(rnd() * (w - 6))
        y = oy - bh - 3 - math.floor(rnd() * 24)
        p.Set(x, y, Rgb("#f3dfa4" if i % 3 else "#fff7dc"), 90 + math.floor(rnd() * 150))
    PaintBox(p, box, P, R, ox, oy, "off")
    return p.im


# ---------------- the picture ----------------

def Draw(tree: dict | None, gifts: list[dict], seed_id, gift_colors: dict, scale: int = 3) -> bytes:
    """tree: color/topper/lights/balls (None: the default). gifts: [{"box": {...}, "opened": bool}] in order."""
    T = tree or {"color": "rojo", "topper": "dorada", "lights": "calidas", "balls": "lisas"}
    Out = Image.new("RGBA", (W, H))
    D = ImageDraw.Draw(Out)
    Top, Bottom = (11, 20, 36), (29, 43, 68)
    for y in range(H):  # the night sky behind it, like the website
        D.line([(0, y), (W, y)], fill=Mix(Top, Bottom, y / (H - 1)))
    Glow = Image.new("RGBA", (W, H))
    GP = Glow.load()
    for y in range(0, H):
        for x in range(0, W):
            d = math.hypot(x - 128, y - 150) / 150
            if d < 1:
                GP[x, y] = (242, 193, 78, round(26 * (1 - d)))
    Out.alpha_composite(Glow)
    Out.alpha_composite(Kit(f"tree-{T.get('color')}" if os.path.exists(os.path.join(KIT, f"tree-{T.get('color')}.png")) else "tree-rojo"), (0, OY))

    r = Rand(Hash(f"arbolito:{seed_id}") or 1)

    def Hang(set_, spot):
        Name, Cells, w, h = SETS[set_]
        c = Cells[math.floor(r() * len(Cells))]
        return Name, c, w, h, round(spot[0] - w / 2), round(spot[1] - h / 2) + OY

    Kind = T.get("balls")
    Orn = []
    if Kind != "sin":
        for spot in SPOTS:
            set_ = MIX[math.floor(r() * len(MIX))] if Kind == "mezcla" else Kind if Kind in SETS else "lisas"
            Orn.append(Hang(set_, spot))
    Small = [Hang("ramitas" if i % 2 else "mini", spot) for i, spot in enumerate(SMALL)] if Kind == "mezcla" else []
    for Name, (cx, cy), w, h, x, y in Small + Orn:
        Out.alpha_composite(Kit(Name).crop((cx, cy, cx + w, cy + h)), (x, y))

    if T.get("lights") != "sin":
        Lights = Kit("lights").crop((0, 0, LIGHT_W, LIGHT_H))
        if T.get("lights") == "colores":
            Lights = Lights.copy()
            LP = Lights.load()
            Hues = [(255, 98, 92), (104, 176, 255), (124, 230, 120), (255, 214, 92), (255, 140, 214)]
            for y in range(LIGHT_H):
                for x in range(LIGHT_W):
                    cr, cg, cb, ca = LP[x, y]
                    if ca and abs(cr - cb) >= 40:
                        k, hue = (cr + cg) / 508, Hues[Hash(f"{x >> 2},{y >> 2}") % len(Hues)]
                        LP[x, y] = (round(hue[0] * k), round(hue[1] * k), round(hue[2] * k), ca)
        Out.alpha_composite(Lights, (LIGHT_X, LIGHT_Y + OY))
    Star = STARS.get(T.get("topper"), 0)
    Out.alpha_composite(Kit("stars").crop((Star * 32, 0, Star * 32 + 32, 30)), (113, OY - 2))

    Placed = sorted(zip(gifts[: len(SLOTS)], SLOTS), key=lambda P_: P_[1][1])
    for G, (sx, sy) in Placed:
        Sprite = Gift(G["box"], gift_colors, G.get("opened", False))
        if G.get("opened"):
            Out.alpha_composite(Sprite, (sx - 32, sy - 58))
        else:
            Out.alpha_composite(Sprite, (round(sx - Sprite.width / 2), sy - Sprite.height))

    Snow = Rand(77)
    for _ in range(34):
        x, y, v = math.floor(Snow() * W), math.floor(Snow() * H), Snow()
        Out.alpha_composite(Image.new("RGBA", (1, 1), (233, 238, 245, round(255 * (0.3 + v * 0.45)))), (x, y))

    Out = Out.resize((W * scale, H * scale), Image.NEAREST)
    Buf = io.BytesIO()
    Out.convert("RGB").save(Buf, "PNG", optimize=True)
    return Buf.getvalue()
