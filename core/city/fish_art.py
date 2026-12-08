"""
The 20 fish of the Plaza (core/city/fishing.py), drawn pixel by pixel: one 32x16 cell each, in fishing.ORDER, into
web/public/plaza/fish.png. Light comes from the top left, like the rest of the Plaza. Run: python -m core.city.fish_art
"""

from pathlib import Path

from PIL import Image

from core.city.fishing import FISH, ORDER

CW, CH = 32, 16
OUT = Path(__file__).resolve().parents[2] / "web" / "public" / "plaza" / "fish.png"
OUTLINE = (24, 18, 30, 255)

# id: (top, side, belly, fin, accent)
COLORS = {
    "sardina": ((70, 96, 140), (150, 175, 200), (225, 232, 240), (110, 130, 165), None),
    "caballa": ((40, 90, 110), (110, 160, 170), (230, 235, 225), (60, 110, 120), (25, 50, 70)),
    "carpa-gris": ((80, 80, 78), (130, 128, 120), (200, 195, 180), (95, 92, 88), None),
    "gobio": ((110, 90, 60), (160, 135, 95), (220, 205, 170), (120, 100, 70), (80, 60, 40)),
    "calamar": ((200, 120, 140), (235, 170, 180), (250, 220, 225), (210, 130, 150), (140, 60, 90)),
    "dorada": ((120, 130, 150), (190, 195, 205), (240, 240, 235), (150, 155, 170), (240, 190, 60)),
    "lubina": ((70, 90, 100), (150, 165, 170), (230, 232, 228), (95, 110, 118), (50, 60, 70)),
    "pez-globo": ((190, 160, 80), (230, 205, 120), (250, 240, 200), (200, 170, 90), (90, 70, 40)),
    "anguila": ((50, 60, 40), (95, 105, 70), (170, 170, 120), (70, 80, 50), None),
    "cangrejo-azul": ((40, 80, 170), (80, 130, 210), (210, 220, 240), (60, 100, 190), (230, 90, 60)),
    "carpa-koi": ((220, 80, 40), (245, 245, 240), (250, 250, 248), (230, 110, 70), (220, 70, 40)),
    "pez-luna": ((110, 120, 135), (170, 178, 188), (225, 228, 232), (130, 140, 155), None),
    "atun-rojo": ((30, 50, 100), (120, 130, 160), (225, 225, 230), (60, 70, 120), (240, 200, 60)),
    "medusa-luz": ((150, 120, 240), (200, 180, 255), (240, 230, 255), (120, 230, 255), (255, 255, 255)),
    "koi-dorada": ((230, 160, 30), (255, 215, 90), (255, 240, 180), (240, 180, 50), (255, 250, 220)),
    "pez-linterna": ((30, 30, 60), (60, 60, 100), (110, 110, 150), (45, 45, 80), (120, 255, 230)),
    "pez-remo": ((180, 190, 205), (220, 225, 235), (245, 245, 250), (230, 60, 70), (150, 160, 180)),
    "raya-estrellada": ((70, 70, 110), (110, 110, 160), (220, 220, 235), (90, 90, 140), (250, 245, 200)),
    "pez-dragon": ((30, 120, 90), (60, 180, 130), (200, 240, 200), (220, 60, 50), (250, 210, 80)),
    "koi-celestial": ((60, 80, 200), (240, 245, 255), (255, 255, 255), (120, 150, 255), (255, 220, 120)),
}


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c[:3]) + (255,)


class Cell:
    def __init__(self):
        self.px = {}

    def put(self, x, y, c):
        if 0 <= x < CW and 0 <= y < CH:
            self.px[(x, y)] = c if len(c) == 4 else (*c, 255)

    def outline(self):
        Edge = {}
        for (x, y) in self.px:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                P = (x + dx, y + dy)
                if P not in self.px and 0 <= P[0] < CW and 0 <= P[1] < CH:
                    Edge[P] = OUTLINE
        self.px.update(Edge)


def body(cell, cx, cy, rx, ry, col, stripes=None):
    """An oval body facing left: top colour above, side in the middle, belly below, lit from the top left."""
    top, side, belly = col[0], col[1], col[2]
    for y in range(CH):
        for x in range(CW):
            d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
            if d <= 1:
                v = (y - (cy - ry)) / (2 * ry)
                c = top if v < 0.35 else side if v < 0.7 else belly
                k = 1.12 if (x - cx) < -rx * 0.2 and v < 0.5 else 0.88 if v > 0.85 else 1.0
                if stripes and stripes(x, y):
                    c = col[4] or col[0]
                cell.put(x, y, shade(c, k))


def eye(cell, x, y, glow=None):
    cell.put(x, y, (20, 20, 28))
    cell.put(x, y - 1, glow or (250, 250, 250))


def tail(cell, x, cy, h, col):
    for i in range(5):
        for y in range(cy - 1 - (i * h) // 4, cy + 2 + (i * h) // 4):
            cell.put(x + i, y, shade(col, 1.0 - i * 0.04))


def fin(cell, x0, x1, y, col, up=True):
    for i, x in enumerate(range(x0, x1)):
        n = 1 + (2 if i < (x1 - x0) // 2 else 1)
        for k in range(n):
            cell.put(x, y - k if up else y + k, col)


def fish(cell, col, f, long=1.0, tall=1.0):
    cx, cy = 14, 8
    rx, ry = 9 * long, 4.2 * tall
    stripes = None
    if f == "caballa":
        stripes = lambda x, y: y < cy - 1 and (x + y) % 4 == 0
    elif f in ("carpa-koi", "koi-dorada", "koi-celestial"):
        stripes = lambda x, y: ((x // 3 + y // 3) % 3 == 0) and y < cy + 1
    elif f == "atun-rojo":
        stripes = lambda x, y: x > cx + 4 and y == cy - 3
    elif f == "gobio":
        stripes = lambda x, y: (x % 4 == 0) and y < cy + 2
    fin(cell, int(cx - 2), int(cx + 4), int(cy - ry), col[3])
    fin(cell, int(cx), int(cx + 3), int(cy + ry), col[3], up=False)
    tail(cell, int(cx + rx) - 1, cy, 5 if tall > 1 else 4, col[3])
    body(cell, cx, cy, rx, ry, col, stripes)
    cell.put(int(cx - rx / 2) + 1, cy + 1, shade(col[3], 0.8))  # gill
    if f == "pez-linterna":
        for i in range(4):
            cell.put(int(cx - rx) + 1 + i // 2, cy - 4 - i, col[3])
        cell.put(int(cx - rx) + 3, cy - 8, col[4])
        cell.put(int(cx - rx) + 2, cy - 8, col[4])
    if f == "dorada":
        cell.put(int(cx - rx) + 3, cy - 2, col[4])
        cell.put(int(cx - rx) + 4, cy - 2, col[4])
    if f == "koi-celestial":
        for x, y in ((8, 4), (16, 5), (12, 10), (20, 9)):
            cell.put(x, y, col[4])
    eye(cell, int(cx - rx) + 3, cy - 1, (180, 255, 240) if f == "pez-linterna" else None)


def eel(cell, col, f):
    import math
    for x in range(3, 30):
        y = 8 + round(2.2 * math.sin(x / 3.2))
        for dy in range(-2, 2):
            v = (dy + 2) / 4
            c = col[0] if v < 0.4 else col[1] if v < 0.8 else col[2]
            cell.put(x, y + dy, shade(c, 1.1 if x < 12 and dy < 0 else 1.0))
        if f in ("pez-remo", "pez-dragon") and x % 2 == 0:
            cell.put(x, y - 3, col[3])
    if f == "pez-dragon":
        for x in range(3, 30, 4):
            cell.put(x, 8 + round(2.2 * math.sin(x / 3.2)), col[4])
        cell.put(2, 6, col[4]); cell.put(1, 5, col[4])  # whiskers
        cell.put(2, 10, col[4]); cell.put(1, 11, col[4])
    if f == "pez-remo":
        for k in range(4):
            cell.put(4 + k, 4 - k // 2, col[3])
    eye(cell, 5, 7)


def round_(cell, col, f):
    if f == "pez-luna":
        body(cell, 15, 8, 7, 7, col)
        for y in range(1, 6):
            cell.put(17, y - 1, col[3])
            cell.put(17, 16 - y, col[3])
        for y in range(6, 11):
            cell.put(22, y, col[3])
    else:  # puffer: a ball with spikes
        body(cell, 15, 8, 7, 6, col)
        for x, y in ((9, 3), (13, 1), (18, 1), (22, 3), (23, 8), (21, 13), (15, 14), (9, 13), (7, 8)):
            cell.put(x, y, col[4])
        tail(cell, 22, 8, 3, col[3])
    eye(cell, 11, 7)


def flat(cell, col, f):
    for y in range(CH):
        for x in range(CW):
            if abs(x - 13) / 11 + abs(y - 8) / 7 <= 1:
                cell.put(x, y, shade(col[1] if y < 9 else col[2], 1.1 if x < 13 and y < 8 else 1.0))
    for x in range(24, 31):
        cell.put(x, 8, col[3])
    for x, y in ((9, 6), (14, 5), (17, 8), (11, 9), (15, 10)):
        cell.put(x, y, col[4])
    eye(cell, 9, 8)


def squid(cell, col, f):
    for y in range(CH):
        for x in range(CW):
            if ((x - 18) / 9) ** 2 + ((y - 8) / 4) ** 2 <= 1:
                cell.put(x, y, shade(col[1] if y < 8 else col[2], 1.1 if y < 7 else 1.0))
    for x in range(24, 29):
        cell.put(x, 5 + (x - 24) // 2, col[3]); cell.put(x, 11 - (x - 24) // 2, col[3])
    for k, y in enumerate((5, 8, 11)):
        for x in range(2, 10):
            cell.put(x, y + (1 if (x + k) % 4 < 2 else 0), shade(col[1], 0.9))
    eye(cell, 12, 7)


def jelly(cell, col, f):
    for y in range(CH):
        for x in range(CW):
            if ((x - 16) / 8) ** 2 + ((y - 6) / 5) ** 2 <= 1 and y <= 8:
                cell.put(x, y, shade(col[1] if y > 3 else col[2], 1.0))
    for x in range(10, 23, 3):
        for y in range(9, 15):
            cell.put(x + (y % 2), y, (*col[3], 255))
    for x, y in ((13, 4), (18, 3), (16, 6)):
        cell.put(x, y, col[4])


def crab(cell, col, f):
    for y in range(CH):
        for x in range(CW):
            if ((x - 16) / 8) ** 2 + ((y - 9) / 4) ** 2 <= 1:
                cell.put(x, y, shade(col[1] if y < 9 else col[0], 1.12 if y < 8 and x < 16 else 1.0))
    for side in (-1, 1):
        for k in range(3):
            cell.put(16 + side * (9 + k), 6 - k // 2, col[4])
        cell.put(16 + side * 11, 4, col[4]); cell.put(16 + side * 12, 4, col[4])
        for k in range(3):
            cell.put(16 + side * (5 + k * 2), 13 + k % 2, col[0])
    eye(cell, 14, 5); eye(cell, 18, 5)


SHAPES = {"fish": fish, "eel": eel, "round": round_, "flat": flat, "squid": squid, "jelly": jelly, "crab": crab}


def Draw(fish_id: str) -> Image.Image:
    C = Cell()
    Shape = FISH[fish_id][5]
    Col = COLORS[fish_id]
    if Shape == "fish":
        long = {"atun-rojo": 1.15, "lubina": 1.05, "gobio": 0.8, "sardina": 0.95}.get(fish_id, 1.0)
        tall = {"dorada": 1.15, "carpa-gris": 1.1, "pez-linterna": 1.1}.get(fish_id, 1.0)
        fish(C, Col, fish_id, long, tall)
    else:
        SHAPES[Shape](C, Col, fish_id)
    C.outline()
    Img = Image.new("RGBA", (CW, CH))
    for (x, y), c in C.px.items():
        Img.putpixel((x, y), c)
    return Img


def Write() -> Path:
    Sheet = Image.new("RGBA", (CW * len(ORDER), CH))
    for i, F in enumerate(ORDER):
        Sheet.paste(Draw(F), (i * CW, 0))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    Sheet.save(OUT, optimize=True)
    return OUT


if __name__ == "__main__":
    print(Write())
