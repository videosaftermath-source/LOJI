"""
The ramen stall minigame's art (Puesto de ramen, /plaza/ramen): drawn here as pixel art, like the Plaza.

- ramen_bg.png (384x240): the stall at night: the kitchen, the hanging order board, the counter with the three
  broth pots and seven trays, and the conveyor belt. The page draws the moving belt, the bowls and the text on top.
- ramen_sprites.png: one 96x80 cell per layer of a bowl (the empty bowl, each broth, the noodles, each topping, in
  that order, see LAYERS) and a row of 24x24 icons (one per ingredient, see INGREDIENTS) for the buttons.

Run `python -m core.city.ramen_art` after changing it; a test checks the pictures are up to date.
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "web", "public", "plaza")
W, H = 384, 240
CELL_W, CELL_H, ICON = 96, 80, 24
INGREDIENTS = ["blanco", "soja", "picante", "fideos", "huevo", "chashu", "cebollino", "nori", "naruto", "chile"]
LAYERS = ["bowl"] + INGREDIENTS  # the cells of the sprite sheet
FONT_PATH = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"

img = d = glow = g = rnd = None


def canvas(w, h, bg=(0, 0, 0, 0)):
    global img, d, glow, g, rnd
    img = Image.new("RGBA", (w, h), bg)
    d = ImageDraw.Draw(img)
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    rnd = random.Random(3)


def flat():
    return Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(1.2)))


def R(x0, y0, x1, y1, c):
    if x1 > x0 and y1 > y0:
        d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=c)


def P(x, y, c):
    d.point((x, y), fill=c)


def E(cx, cy, rx, ry, c):
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=c)


def light(cx, cy, r, c, a=90):
    for k in range(r, 0, -2):
        al = int(a * (1 - k / r) ** 1.4)
        g.ellipse([cx - k, cy - k, cx + k, cy + k], fill=c + (al,))


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


WOOD = [(40, 22, 22), (64, 36, 30), (92, 54, 38), (124, 78, 50), (160, 108, 66), (196, 146, 92)]
RED = [(70, 14, 18), (120, 24, 28), (170, 40, 36), (214, 64, 48), (240, 110, 80)]
GOLD = [(110, 74, 28), (170, 124, 46), (220, 176, 78), (250, 220, 140)]
STEEL = [(40, 42, 52), (70, 74, 88), (110, 116, 132), (160, 166, 182), (210, 214, 226)]
BROTH = {"blanco": (236, 226, 196), "soja": (150, 88, 40), "picante": (206, 48, 28)}
TW = 40
TRAYS = [(92, "fideos"), (133, "huevo"), (174, "chashu"), (215, "cebollino"), (256, "nori"), (297, "naruto"), (338, "chile")]
POTS = [(16, "blanco"), (44, "soja"), (72, "picante")]
BOARD = (226, 10, 378, 110)


def background():
    canvas(W, H, (0, 0, 0, 255))
    global WOOD
    _WOOD = [(40, 22, 22), (64, 36, 30), (92, 54, 38), (124, 78, 50), (160, 108, 66), (196, 146, 92)]
    _RED = [(70, 14, 18), (120, 24, 28), (170, 40, 36), (214, 64, 48), (240, 110, 80)]
    _GOLD = [(110, 74, 28), (170, 124, 46), (220, 176, 78), (250, 220, 140)]
    _STEEL = [(40, 42, 52), (70, 74, 88), (110, 116, 132), (160, 166, 182), (210, 214, 226)]

    # ---------------- back wall ----------------
    R(0, 0, W, 118, WOOD[1])
    for x in range(0, W, 12):  # vertical planks
        c = rnd.choice([WOOD[1], WOOD[1], WOOD[2]])
        R(x, 14, x + 12, 104, c)
        R(x, 14, x + 1, 104, WOOD[0])
        R(x + 1, 14, x + 2, 104, shade(c, 1.15))
        for _ in range(2):
            yy = rnd.randrange(20, 100)
            R(x + 4, yy, x + 8, yy + 1, shade(c, 0.85))
    # noren curtain at the top: indigo with white 拉麺
    R(0, 0, W, 16, (30, 36, 78))
    for x in range(0, W, 48):
        R(x, 0, x + 1, 16, (16, 20, 46))
    R(0, 15, W, 17, (18, 22, 50))
    R(0, 102, W, 108, WOOD[0]); R(0, 102, W, 103, WOOD[3])  # beam behind the counter

    # the big stockpot on the stove, left
    R(14, 92, 78, 104, (30, 26, 30))
    for fx in range(20, 74, 6):  # the fire
        R(fx, 88, fx + 3, 92, (240, 120, 40)); P(fx + 1, 87, (255, 200, 90))
    light(46, 92, 40, (255, 120, 40), 70)
    R(18, 50, 74, 90, STEEL[2]); R(18, 50, 22, 90, STEEL[3]); R(70, 50, 74, 90, STEEL[1])
    R(16, 48, 76, 53, STEEL[3]); R(16, 48, 76, 49, STEEL[4])
    for hx in (12, 76):
        R(hx, 58, hx + 4, 62, STEEL[1])
    for y in range(56, 88, 8):
        R(22, y, 70, y + 1, STEEL[1])
    # steam
    for sx, sy, r in [(32, 42, 5), (46, 36, 6), (60, 41, 5), (40, 28, 5), (54, 25, 4), (47, 16, 4)]:
        g.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(230, 220, 230, 70))

    # utensil rail with ladles
    R(86, 30, 140, 32, STEEL[2])
    for i, ux in enumerate(range(90, 138, 9)):
        R(ux, 32, ux + 1, 52, STEEL[3])
        if i % 2:
            E(ux, 55, 3, 3, STEEL[3]); E(ux, 55, 2, 2, STEEL[1])
        else:
            R(ux - 2, 52, ux + 3, 58, WOOD[4]); R(ux - 2, 52, ux + 3, 53, WOOD[5])

    # round window with the moon
    E(170, 52, 19, 19, WOOD[0]); E(170, 52, 16, 16, (20, 26, 60))
    for sx, sy in [(160, 44), (176, 40), (166, 62), (180, 58)]:
        P(sx, sy, (230, 230, 255))
    E(176, 48, 6, 6, (250, 236, 180)); E(179, 46, 5, 5, (20, 26, 60))
    light(176, 48, 14, (250, 236, 180), 40)
    for x in range(154, 188, 8):
        R(x, 36, x + 1, 69, WOOD[0])
    R(152, 51, 189, 53, WOOD[0])


    # paper lanterns
    def lantern(cx, top, c=RED):
        R(cx, top - 8, cx + 1, top, WOOD[0])
        R(cx - 4, top, cx + 5, top + 2, WOOD[0])
        E(cx, top + 9, 7, 8, c[3]); E(cx - 2, top + 8, 4, 6, c[4])
        for yy in (top + 5, top + 9, top + 13):
            R(cx - 6, yy, cx + 7, yy + 1, c[2])
        R(cx - 4, top + 16, cx + 5, top + 18, WOOD[0])
        R(cx, top + 18, cx + 1, top + 22, GOLD[2])
        light(cx, top + 9, 34, (255, 110, 60), 85)


    lantern(118, 70 - 10)
    lantern(206, 26)

    # ---------------- order board (hanging, right) ----------------
    bx0, by0, bx1, by1 = 226, 10, 378, 110
    for cx in (bx0 + 14, bx1 - 14):
        R(cx, 0, cx + 1, by0, STEEL[2])
    R(bx0 - 2, by0 - 2, bx1 + 2, by1 + 2, WOOD[0])
    R(bx0, by0, bx1, by1, WOOD[3]); R(bx0, by0, bx1, by0 + 1, WOOD[4])
    R(bx0 + 5, by0 + 5, bx1 - 5, by1 - 5, (236, 226, 200))  # the paper
    R(bx0 + 5, by1 - 6, bx1 - 5, by1 - 5, (200, 188, 160))
    light(300, 60, 60, (255, 220, 160), 25)

    # ---------------- counter with the ingredient trays ----------------
    R(0, 108, W, 158, WOOD[2])
    R(0, 108, W, 110, WOOD[4])
    R(0, 150, W, 158, WOOD[1]); R(0, 150, W, 151, WOOD[3])


    def broth_pot(cx, c, label):
        R(cx - 12, 120, cx + 13, 146, (34, 30, 36)); R(cx - 12, 120, cx - 10, 146, (60, 56, 64))
        E(cx, 120, 13, 5, (60, 56, 64)); E(cx, 120, 11, 4, c); E(cx - 3, 119, 5, 1, shade(c, 1.2))
        R(cx + 6, 98, cx + 8, 120, STEEL[3])  # ladle handle
        R(cx + 3, 96, cx + 11, 99, STEEL[2])
        for yy in range(126, 144, 6):
            R(cx - 12, yy, cx + 13, yy + 1, (24, 20, 26))


    broth_pot(16, (236, 226, 196), "blanco")
    broth_pot(44, (150, 88, 40), "soja")
    broth_pot(72, (206, 48, 28), "picante")
    light(72, 118, 16, (255, 90, 40), 40)

    trays = [(92, "fideos"), (133, "huevo"), (174, "chashu"), (215, "cebollino"), (256, "nori"), (297, "naruto"), (338, "chile")]
    TW = 40


    def tray(x, kind):
        R(x, 116, x + TW - 2, 148, WOOD[0])
        R(x + 2, 118, x + TW - 4, 146, (44, 30, 28))
        r = random.Random(hash(kind) & 0xffff)
        cx0, cy0 = x + 3, 119
        if kind == "fideos":
            for row in range(6):
                for k in range(0, 33, 2):
                    yy = cy0 + 2 + row * 4 + (1 if (k // 2) % 2 else 0)
                    P(cx0 + k, yy, (240, 210, 120)); P(cx0 + k + 1, yy, (214, 178, 90))
        elif kind == "huevo":
            for i in range(6):
                ex, ey = cx0 + 6 + (i % 3) * 11, cy0 + 7 + (i // 3) * 13
                E(ex, ey, 5, 4, (250, 246, 236)); E(ex, ey, 3, 2, (252, 176, 30)); P(ex - 1, ey - 1, (255, 220, 120))
        elif kind == "chashu":
            for i in range(5):
                ex, ey = cx0 + 7 + (i % 3) * 11, cy0 + 7 + (i // 3) * 13
                E(ex, ey, 6, 5, (150, 80, 50)); E(ex, ey, 4, 3, (236, 168, 150)); E(ex + 1, ey, 2, 1, (250, 214, 200))
        elif kind == "cebollino":
            for _ in range(60):
                px, py = cx0 + r.randrange(0, 33), cy0 + r.randrange(1, 26)
                E(px, py, 1, 1, r.choice([(110, 190, 70), (70, 150, 50), (150, 220, 100)]))
        elif kind == "nori":
            for i in range(4):
                nx, ny = cx0 + 2 + i * 8, cy0 + 2 + (i % 2) * 2
                R(nx, ny, nx + 7, ny + 22, (26, 44, 30)); R(nx, ny, nx + 1, ny + 22, (50, 76, 50))
        elif kind == "naruto":
            for i in range(6):
                ex, ey = cx0 + 6 + (i % 3) * 11, cy0 + 7 + (i // 3) * 13
                E(ex, ey, 5, 5, (246, 242, 236)); E(ex, ey, 3, 3, (236, 120, 150)); E(ex, ey, 2, 2, (246, 242, 236)); P(ex, ey, (236, 120, 150))
        elif kind == "chile":
            for _ in range(26):
                px, py = cx0 + r.randrange(1, 31), cy0 + r.randrange(2, 24)
                R(px, py, px + 3, py + 1, r.choice([(220, 30, 20), (190, 20, 20), (250, 70, 40)])); P(px + 3, py, (60, 140, 40))
            light(x + 20, 132, 18, (255, 60, 30), 30)


    for x, k in trays:
        tray(x, k)

    # ---------------- the conveyor belt ----------------
    R(0, 158, W, 240, (30, 30, 36))
    belt_top, belt_bot = 164, 228
    R(0, belt_top, W, belt_bot, (70, 72, 82))
    for x in range(-20, W + 20, 26):  # slats, slanted a little
        for y in range(belt_top, belt_bot):
            xx = x + (y - belt_top) // 6
            P(xx, y, (46, 48, 58)); P(xx + 1, y, (96, 98, 110))
    R(0, belt_top, W, belt_top + 2, (120, 122, 136))
    R(0, belt_bot, W, belt_bot + 3, (40, 40, 48))
    for x in range(6, W, 22):  # rollers
        E(x, belt_bot + 6, 4, 4, (24, 24, 30)); E(x, belt_bot + 6, 2, 2, (90, 92, 104))
    R(0, 236, W, 240, (20, 20, 24))
    # arrow decals
    for x in (250, 300, 350):
        for k in range(5):
            R(x + k, 222 - (4 - k), x + k + 1, 222 + (4 - k) + 1, (200, 170, 60))

    # the noren's letters
    font = ImageFont.truetype(FONT_PATH, 11, index=1)
    for cx in (48, 192):
        d.text((cx - 12, 2), "拉麺", font=font, fill=(240, 236, 228))
    return flat().convert("RGB")


def bowl(cx, cy):
    """The empty bowl: deep red lacquer, a gold rim, a dark inside."""
    E(cx + 4, cy + 40, 38, 7, (30, 30, 36, 160))
    R(cx - 16, cy + 30, cx + 17, cy + 38, RED[0]); E(cx, cy + 38, 16, 3, RED[0])
    E(cx, cy + 6, 41, 30, RED[0]); E(cx - 3, cy + 6, 37, 28, RED[1]); E(cx - 10, cy + 6, 22, 24, RED[2])
    for k in range(-30, 31, 10):
        E(cx + k, cy + 20 - abs(k) // 6, 2, 2, GOLD[2])
    E(cx, cy, 42, 14, GOLD[1]); E(cx, cy - 1, 41, 13, GOLD[2]); E(cx - 8, cy - 3, 30, 8, GOLD[3])
    E(cx, cy, 39, 12, RED[0]); E(cx, cy + 1, 37, 11, (60, 16, 18))


def inside(cx, cy, x, y, rx=34, ry=9):
    return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 < 1


def layer(name, cx, cy):
    """One ingredient as it sits in a bowl centred at (cx, cy)."""
    r = random.Random(name)
    if name in BROTH:
        c = BROTH[name]
        E(cx, cy + 1, 37, 11, c); E(cx - 6, cy - 1, 22, 5, shade(c, 1.15))
        for ox, oy in [(-28, 4), (20, 6), (30, -1), (-18, -5)]:
            P(cx + ox, cy + oy, shade(c, 1.3))
    elif name == "fideos":
        for row in range(5):
            y0 = cy - 6 + row * 3
            for k in range(-28, 28):
                yy = y0 + int(round(math.sin(k * 0.6 + row) * 1.2))
                if inside(cx, cy + 1, cx + k, yy):
                    P(cx + k, yy, (244, 214, 124)); P(cx + k, yy + 1, (210, 170, 84))
    elif name == "huevo":  # two halves of a soft egg
        for ex, ey in [(-20, -2), (-9, 2)]:
            E(cx + ex, cy + ey + 4, 8, 2, (200, 190, 170))
            E(cx + ex, cy + ey, 9, 6, (250, 246, 236)); E(cx + ex, cy + ey, 5, 4, (252, 176, 30)); E(cx + ex, cy + ey, 3, 2, (255, 140, 20))
            P(cx + ex - 3, cy + ey - 3, (255, 255, 250)); P(cx + ex - 2, cy + ey - 2, (255, 226, 150))
    elif name == "chashu":  # two slices of pork
        for ox, oy in [(10, -4), (20, 1)]:
            E(cx + ox, cy + oy, 10, 6, (110, 52, 32)); E(cx + ox, cy + oy, 8, 5, (226, 150, 128))
            E(cx + ox, cy + oy, 5, 3, (240, 190, 170)); E(cx + ox + 1, cy + oy - 1, 2, 1, (252, 226, 214))
    elif name == "cebollino":
        for _ in range(26):
            x, y = cx + r.randrange(-26, 27), cy + r.randrange(-6, 8)
            if inside(cx, cy + 1, x, y):
                R(x, y, x + 2, y + 2, r.choice([(110, 190, 70), (70, 150, 50), (150, 220, 100)]))
    elif name == "nori":  # two sheets standing at the back
        for ox in (22, 30):
            R(cx + ox, cy - 18, cx + ox + 9, cy + 2, (22, 38, 26)); R(cx + ox, cy - 18, cx + ox + 1, cy + 2, (60, 90, 60))
            R(cx + ox + 2, cy - 14, cx + ox + 8, cy - 13, (40, 64, 44)); R(cx + ox + 2, cy - 8, cx + ox + 8, cy - 7, (40, 64, 44))
    elif name == "naruto":  # two fish-cake slices with the pink swirl
        for ox, oy in [(-2, 5), (9, 6)]:
            E(cx + ox, cy + oy, 6, 4, (220, 210, 200)); E(cx + ox, cy + oy - 1, 6, 4, (250, 246, 240))
            E(cx + ox, cy + oy - 1, 4, 2, (236, 100, 140)); E(cx + ox, cy + oy - 1, 2, 1, (250, 246, 240)); P(cx + ox + 1, cy + oy - 1, (236, 100, 140))
    elif name == "chile":
        for _ in range(14):
            x, y = cx + r.randrange(-24, 25), cy + r.randrange(-6, 8)
            if inside(cx, cy + 1, x, y):
                R(x, y, x + 3, y + 1, r.choice([(220, 30, 20), (190, 20, 20), (250, 70, 40)])); P(x + 3, y, (60, 140, 40))


def icon(name, x0, y0):
    """A 24x24 picture of each ingredient, for the buttons."""
    cx, cy = x0 + 12, y0 + 12
    if name in BROTH:
        R(x0 + 3, y0 + 9, x0 + 21, y0 + 22, (34, 30, 36)); R(x0 + 3, y0 + 9, x0 + 5, y0 + 22, (60, 56, 64))
        E(cx, y0 + 9, 9, 3, (60, 56, 64)); E(cx, y0 + 9, 8, 2, BROTH[name])
        R(cx + 4, y0 + 1, cx + 6, y0 + 9, STEEL[3])
    elif name == "fideos":
        for row in range(5):
            for k in range(-9, 10):
                y = cy - 5 + row * 3 + int(round(math.sin(k * 0.8 + row) * 1.2))
                P(cx + k, y, (244, 214, 124)); P(cx + k, y + 1, (210, 170, 84))
    elif name == "huevo":
        E(cx, cy, 9, 7, (250, 246, 236)); E(cx, cy, 5, 4, (252, 176, 30)); P(cx - 2, cy - 2, (255, 226, 150))
    elif name == "chashu":
        E(cx, cy, 9, 7, (130, 66, 40)); E(cx, cy, 7, 5, (236, 168, 150)); E(cx + 1, cy, 4, 2, (250, 214, 200))
    elif name == "cebollino":
        r = random.Random(4)
        for _ in range(22):
            x, y = cx + r.randrange(-9, 10), cy + r.randrange(-8, 9)
            R(x, y, x + 2, y + 2, r.choice([(110, 190, 70), (70, 150, 50), (150, 220, 100)]))
    elif name == "nori":
        R(cx - 6, cy - 9, cx + 7, cy + 10, (26, 44, 30)); R(cx - 6, cy - 9, cx - 5, cy + 10, (60, 90, 60))
    elif name == "naruto":
        E(cx, cy, 9, 9, (246, 242, 236)); E(cx, cy, 6, 6, (236, 120, 150)); E(cx, cy, 4, 4, (246, 242, 236)); E(cx, cy, 2, 2, (236, 120, 150))
    elif name == "chile":
        r = random.Random(5)
        for _ in range(9):
            x, y = cx + r.randrange(-9, 7), cy + r.randrange(-8, 9)
            R(x, y, x + 4, y + 2, r.choice([(220, 30, 20), (190, 20, 20), (250, 70, 40)])); R(x + 4, y, x + 5, y + 1, (60, 140, 40))


def sprites():
    canvas(CELL_W * len(LAYERS), CELL_H + ICON)
    for i, name in enumerate(LAYERS):
        cx, cy = i * CELL_W + 48, 26
        if name == "bowl":
            bowl(cx, cy)
        else:
            layer(name, cx, cy)
    for i, name in enumerate(INGREDIENTS):
        icon(name, i * ICON, CELL_H)
    return img


def Write(out_dir: str = OUT_DIR):
    os.makedirs(out_dir, exist_ok=True)
    background().save(os.path.join(out_dir, "ramen_bg.png"), optimize=True)
    sprites().save(os.path.join(out_dir, "ramen_sprites.png"), optimize=True)


if __name__ == "__main__":
    Write()
