"""
The first Plaza, drawn in code (the harbour quarter). The website no longer uses it: the Plaza now comes from the
pictures in core/city/assets/plaza (see core/city/plaza_art.py). What stays here is the kit the other rooms are drawn
with (the palette, layers, planks, tiles, text…; see core/city/tearoom.py) and Walkable(), which reads any map's grid.

`python -m core.city.plaza <folder>` still draws it into that folder, to look at; it used to write web/public/plaza/
- ground_day.png / ground_night.png: everything that is always behind people;
- props_day.png / props_night.png: things people walk in front of or behind (sorted by their base), and overlays that
  are always on top (strings of lanterns);
- plaza.json: the size, where people can walk (a grid of CELL px), the props, the doors and where people appear.

Three zones, from top to bottom: the street of lanterns (shops that open the website's sections), the wooden terraces,
and the harbour with its piers and boats.
"""

import base64
import json
import os
import random
import sys
from contextlib import contextmanager

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1024, 640
CELL = 8
OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "web", "public", "plaza")
FONT_PATH = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"

# ---------------- palette (hue-shifted ramps, dark -> light) ----------------
WOOD = [(46, 26, 28), (78, 44, 38), (116, 70, 48), (156, 102, 62), (194, 140, 86), (222, 180, 120)]
DECK = [(60, 36, 32), (96, 60, 44), (134, 90, 58), (170, 124, 78), (204, 162, 104)]
DARKWOOD = [(30, 20, 26), (52, 32, 34), (76, 48, 42), (102, 66, 50)]
GREY = [(30, 34, 48), (48, 54, 72), (70, 78, 98), (98, 106, 128), (132, 140, 160)]
RED = [(70, 20, 30), (118, 34, 38), (164, 52, 44), (204, 82, 56), (232, 124, 80)]
REDROOF = [(64, 22, 28), (104, 34, 36), (146, 50, 42), (184, 76, 52), (214, 110, 70)]
PLASTER = [(120, 110, 104), (170, 160, 146), (206, 198, 180), (232, 226, 208)]
STONE = [(52, 56, 70), (82, 86, 102), (108, 112, 128), (136, 140, 154), (166, 170, 180)]
WARMSTONE = [(64, 58, 60), (96, 88, 86), (124, 116, 108), (152, 144, 132), (180, 172, 158)]
WATER = [(14, 36, 58), (20, 52, 78), (30, 74, 100), (52, 104, 128), (96, 150, 166)]
GOLD = [(104, 70, 28), (162, 118, 44), (214, 170, 76), (246, 214, 130)]
NAVY = [(18, 22, 44), (28, 36, 70), (44, 56, 98)]
GREEN = [(22, 46, 36), (34, 72, 44), (56, 104, 52), (92, 140, 62), (140, 176, 84)]
PAPER = [(196, 170, 124), (232, 210, 160), (250, 236, 196)]
LANTERN = [(120, 24, 24), (196, 44, 34), (236, 96, 48), (255, 170, 90)]
YEL = [(200, 150, 50), (255, 214, 110), (255, 240, 180)]
RLN = [(170, 40, 36), (236, 90, 60), (255, 150, 110)]
OUT = (24, 16, 22)
WIN_DARK = (110, 70, 30)

rnd = random.Random(7)
LIGHTS = []  # (x, y, radius, (r, g, b), strength) in map pixels


# ---------------- layers ----------------
class Layer:
    """A piece of the picture: the ground (the whole map) or one prop. Drawn in map coordinates."""

    def __init__(self, x0, y0, w, h, opaque=False):
        self.x0, self.y0, self.w, self.h = x0, y0, w, h
        self.alb = Image.new("RGBA", (w, h), (0, 0, 0, 255 if opaque else 0))
        self.emi = Image.new("RGB", (w, h), (0, 0, 0))
        self.D, self.E = ImageDraw.Draw(self.alb), ImageDraw.Draw(self.emi)


CUR: Layer = None


@contextmanager
def on(layer):
    global CUR
    Old, CUR = CUR, layer
    try:
        yield layer
    finally:
        CUR = Old


def _c(c):
    return (*c, 255) if len(c) == 3 else c


def R(x0, y0, x1, y1, c, emi=False):
    L = CUR
    if x1 > x0 and y1 > y0:
        (L.E if emi else L.D).rectangle([x0 - L.x0, y0 - L.y0, x1 - 1 - L.x0, y1 - 1 - L.y0], fill=c if emi else _c(c))


def P(x, y, c):
    L = CUR
    if 0 <= x - L.x0 < L.w and 0 <= y - L.y0 < L.h:
        L.alb.putpixel((x - L.x0, y - L.y0), _c(c))


def EP(x, y, c):
    L = CUR
    if 0 <= x - L.x0 < L.w and 0 <= y - L.y0 < L.h:
        L.emi.putpixel((x - L.x0, y - L.y0), c)


def get(x, y):
    L = CUR
    if 0 <= x - L.x0 < L.w and 0 <= y - L.y0 < L.h:
        return L.alb.getpixel((x - L.x0, y - L.y0))[:3]
    return (0, 0, 0)


def glow(x0, y0, x1, y1, c, bright=None):
    R(x0, y0, x1, y1, c)
    R(x0, y0, x1, y1, bright or c, emi=True)


def light(x, y, r, c=(255, 150, 70), s=1.0):
    LIGHTS.append((x, y, r, c, s))


def ellipse(cx, cy, rx, ry, c, emi=False):
    if rx < 1 or ry < 1:
        return
    L = CUR
    (L.E if emi else L.D).ellipse([cx - rx - L.x0, cy - ry - L.y0, cx + rx - 1 - L.x0, cy + ry - 1 - L.y0], fill=c if emi else _c(c))


_FONT = None


def text(x, y, s, c, emissive=None):
    global _FONT
    _FONT = _FONT or ImageFont.truetype(FONT_PATH, 12, index=1)
    L = CUR
    L.D.text((x - L.x0, y - L.y0), s, font=_FONT, fill=_c(c))
    if emissive:
        L.E.text((x - L.x0, y - L.y0), s, font=_FONT, fill=emissive)


def shadow(cx, cy, rx, ry, a=90):
    """A soft dark ellipse on the ground under something."""
    L = CUR
    Over = Image.new("RGBA", (L.w, L.h), (0, 0, 0, 0))
    ImageDraw.Draw(Over).ellipse([cx - rx - L.x0, cy - ry - L.y0, cx + rx - 1 - L.x0, cy + ry - 1 - L.y0], fill=(10, 8, 20, a))
    L.alb.alpha_composite(Over)


# ---------------- textures ----------------
def planks_v(x0, y0, x1, y1, ramp, w=5):
    R(x0, y0, x1, y1, ramp[2])
    for x in range(x0, x1, w):
        R(x, y0, x + 1, y1, ramp[0])
        R(x + 1, y0, x + 2, y1, ramp[3])
        R(x + w - 1, y0, x + w, y1, ramp[1])
        for _ in range(max(1, (y1 - y0) // 20)):
            if rnd.random() < .5:
                P(x + 2 + rnd.randrange(max(1, w - 3)), rnd.randrange(y0 + 2, max(y0 + 3, y1 - 2)), ramp[1])


def planks_h(x0, y0, x1, y1, ramp, h=4):
    R(x0, y0, x1, y1, ramp[2])
    for y in range(y0, y1, h):
        R(x0, y, x1, y + 1, ramp[3])
        R(x0, y + h - 1, x1, y + h, ramp[0])
        for x in range(x0 + rnd.randrange(0, 24), x1, rnd.choice([22, 26, 30])):
            R(x, y, x + 1, y + h, ramp[0])
            P(x + 1, y + 1, ramp[-1])
        if rnd.random() < .3:
            P(rnd.randrange(x0, x1), y + 2, ramp[1])


def roof_top(x0, y0, x1, y1, ramp):
    R(x0, y0, x1, y1, ramp[1])
    for x in range(x0, x1, 6):
        R(x, y0, x + 2, y1, ramp[0])
        R(x + 2, y0, x + 3, y1, ramp[3])
        R(x + 3, y0, x + 5, y1, ramp[2])
    for y in range(y0 + 3, y1, 5):
        for x in range(x0, x1, 6):
            R(x + 2, y, x + 6, y + 1, ramp[1])
            P(x + 2, y - 1, ramp[-1])


def eave(x0, y0, x1, y1, ramp, upturn=6, ends=True):
    for y in range(y0, y1):
        t = (y - y0) / max(1, y1 - y0 - 1)
        R(x0 - int(t * 6), y, x1 + int(t * 6), y + 1, ramp[1])
    for x in range(x0 - 6, x1 + 6, 6):
        for y in range(y0, y1 - 3):
            t = (y - y0) / max(1, y1 - y0 - 1)
            xl, xr = x0 - int(t * 6), x1 + int(t * 6)
            if xl <= x < xr - 4:
                P(x, y, ramp[0]); P(x + 1, y, ramp[0]); P(x + 2, y, ramp[3]); P(x + 3, y, ramp[2]); P(x + 4, y, ramp[2])
    for i in range(upturn):
        R(x0 - 6 - i, y1 - 4 - i, x0 - 4 - i, y1 - 2 - i, ramp[0])
        R(x1 + 4 + i, y1 - 4 - i, x1 + 6 + i, y1 - 2 - i, ramp[0])
    P(x0 - 6 - upturn, y1 - 4 - upturn, ramp[3]); P(x1 + 5 + upturn, y1 - 4 - upturn, ramp[3])
    R(x0 - 6, y1 - 3, x1 + 6, y1, ramp[0])
    if ends:
        for x in range(x0 - 4, x1 + 5, 6):
            R(x, y1 - 3, x + 3, y1 - 1, ramp[3]); P(x, y1 - 3, ramp[-1])
    R(x0 - 6, y1, x1 + 6, y1 + 2, (16, 12, 20))


def ridge(x0, x1, y, ramp):
    R(x0, y, x1, y + 4, ramp[0]); R(x0, y, x1, y + 1, ramp[3])
    for x in range(x0 + 3, x1 - 3, 8):
        P(x, y + 2, ramp[2])
    for s, x in ((-1, x0), (1, x1 - 1)):
        for i in range(5):
            P(x + s * i, y - i // 2, ramp[0]); P(x + s * i, y - i // 2 - 1, ramp[0])
        P(x + s * 5, y - 4, ramp[3]); P(x + s * 4, y - 4, ramp[0])


def lattice(x0, y0, x1, y1, frame, lit=PAPER, dark=WIN_DARK):
    glow(x0, y0, x1, y1, lit[1], lit[2])
    for x in range(x0, x1, 4):
        R(x, y0, x + 1, y1, frame); R(x, y0, x + 1, y1, dark, emi=True)
    for y in range(y0, y1, 4):
        R(x0, y, x1, y + 1, frame); R(x0, y, x1, y + 1, dark, emi=True)
    R(x0 - 1, y0 - 1, x1 + 1, y0, frame); R(x0 - 1, y1, x1 + 1, y1 + 1, frame)
    R(x0 - 1, y0, x0, y1, frame); R(x1, y0, x1 + 1, y1, frame)


def lantern(cx, top, size=1, c=LANTERN, s=1.2):
    w, h = 6 + 2 * size, 7 + 2 * size
    R(cx, top - 4, cx + 1, top, DARKWOOD[0])
    R(cx - w // 2 + 1, top, cx + w // 2, top + 1, DARKWOOD[0])
    for y in range(h):
        t = abs(y - h / 2 + .5) / (h / 2)
        half = int(round((w / 2) * (1 - t * t * .45)))
        R(cx - half + 1, top + 1 + y, cx + half, top + 2 + y, c[1])
        R(cx - half + 1, top + 1 + y, cx + half, top + 2 + y, c[2], emi=True)
        P(cx - half + 2, top + 1 + y, c[2]); EP(cx - half + 2, top + 1 + y, c[3])
    for y in range(2, h, 3):
        R(cx - w // 2 + 2, top + 1 + y, cx + w // 2 - 1, top + 2 + y, c[0])
        R(cx - w // 2 + 2, top + 1 + y, cx + w // 2 - 1, top + 2 + y, c[1], emi=True)
    R(cx - w // 2 + 2, top + h + 1, cx + w // 2 - 1, top + h + 2, DARKWOOD[0])
    R(cx, top + h + 2, cx + 1, top + h + 5, GOLD[1])
    light(cx, top + h // 2, 46 + 10 * size, (255, 120, 60), s)


def paper_lantern(cx, top, c):
    R(cx - 2, top, cx + 2, top + 5, c[0]); R(cx - 2, top, cx + 2, top + 5, c[1], emi=True)
    P(cx - 2, top + 1, c[1]); EP(cx - 2, top + 1, c[2])
    R(cx - 2, top, cx + 2, top + 1, DARKWOOD[0]); R(cx - 2, top + 5, cx + 2, top + 6, DARKWOOD[0])
    light(cx, top + 3, 26, (255, 170, 80), .5)


def string(x0, y0, x1, y1, sag, n, colors):
    pts = []
    for i in range(x1 - x0 + 1):
        t = i / max(1, x1 - x0)
        yy = int(round(y0 + (y1 - y0) * t + sag * 4 * t * (1 - t)))
        P(x0 + i, yy, DARKWOOD[0]); pts.append((x0 + i, yy))
    for k in range(1, n + 1):
        x, yy = pts[int(k * (len(pts) - 1) / (n + 1))]
        paper_lantern(x, yy + 1, colors[k % len(colors)])


def pine(x, y, big=False):
    """A pine tree (or a small one in a pot), base at (x, y)."""
    if not big:
        R(x - 4, y - 6, x + 4, y, RED[1]); R(x - 4, y - 6, x - 3, y, RED[2]); R(x - 5, y - 7, x + 5, y - 6, RED[2])
        R(x, y - 13, x + 1, y - 7, WOOD[1])
        for cx, cy, r in ((x - 3, y - 12, 4), (x + 3, y - 15, 4), (x - 1, y - 18, 3)):
            ellipse(cx, cy, r + 1, r - 1, GREEN[1]); ellipse(cx, cy - 1, r, r - 2, GREEN[2]); P(cx - 2, cy - 2, GREEN[3])
        return
    R(x - 2, y - 22, x + 2, y, WOOD[1]); R(x - 2, y - 22, x - 1, y, WOOD[2])
    for i in range(6):
        P(x - 3 - i, y - 18 - i, WOOD[1]); P(x + 3 + i, y - 24 - i // 2, WOOD[1])
    for cx, cy, rx, ry in ((x - 12, y - 26, 12, 5), (x + 12, y - 32, 13, 5), (x - 4, y - 40, 14, 6), (x + 6, y - 48, 10, 5), (x - 2, y - 55, 7, 4)):
        ellipse(cx, cy + 1, rx + 1, ry + 1, GREEN[0]); ellipse(cx, cy, rx, ry, GREEN[1]); ellipse(cx - 1, cy - 1, rx - 2, ry - 2, GREEN[2])
        for k in range(rx // 2):
            P(cx - rx + 3 + 2 * k, cy - ry + 1 + (k % 2), GREEN[3])


def stone_lion(x, y, flip=1):
    R(x - 5, y - 4, x + 5, y, STONE[1]); R(x - 5, y - 4, x + 5, y - 3, STONE[3])
    R(x - 4, y - 12, x + 3, y - 4, STONE[2]); R(x - 4, y - 12, x - 3, y - 4, STONE[3])
    R(x - 5, y - 16, x + 4, y - 11, STONE[2]); R(x - 5, y - 16, x + 4, y - 15, STONE[3])
    for i in range(-5, 4, 2):
        P(x + i, y - 11, STONE[1])
    P(x - 3, y - 14, OUT); P(x + 1, y - 14, OUT)
    R(x - 2, y - 12, x + 1, y - 11, STONE[0])
    ellipse(x + 4 * flip, y - 6, 3, 2, STONE[3])


def stone_lantern(x, y):
    """A stone lantern (it glows at night), base at (x, y)."""
    R(x - 6, y - 4, x + 6, y, STONE[1]); R(x - 6, y - 4, x + 6, y - 3, STONE[3])
    R(x - 2, y - 14, x + 2, y - 4, STONE[2]); R(x - 2, y - 14, x - 1, y - 4, STONE[3])
    R(x - 5, y - 22, x + 5, y - 14, STONE[2]); R(x - 5, y - 22, x - 4, y - 14, STONE[3])
    glow(x - 3, y - 20, x + 3, y - 16, (230, 170, 90), (255, 200, 110))
    for i in range(4):
        R(x - 8 + i, y - 25 - i, x + 8 - i, y - 24 - i, STONE[2 if i else 1])
    R(x - 8, y - 23, x + 8, y - 22, STONE[0])
    R(x - 1, y - 30, x + 1, y - 28, STONE[3])
    light(x, y - 18, 44, (255, 170, 90), .8)


def bench(x0, y, w=40):
    """A wooden bench seen from the front, its seat's front edge at y."""
    R(x0, y - 10, x0 + w, y - 8, WOOD[3]); R(x0, y - 10, x0 + w, y - 9, WOOD[4])     # backrest
    R(x0 + 3, y - 8, x0 + 5, y - 4, WOOD[1]); R(x0 + w - 5, y - 8, x0 + w - 3, y - 4, WOOD[1])
    R(x0 - 1, y - 5, x0 + w + 1, y - 2, WOOD[3]); R(x0 - 1, y - 5, x0 + w + 1, y - 4, WOOD[4])  # seat
    R(x0 - 1, y - 2, x0 + w + 1, y - 1, WOOD[1])
    for lx in (x0 + 2, x0 + w - 4):
        R(lx, y - 1, lx + 2, y + 3, DARKWOOD[1])


def crates(x, y):
    for dx, dy in ((0, 0), (14, 0), (6, -10)):
        bx, by = x + dx, y + dy
        R(bx, by - 12, bx + 13, by, WOOD[2]); R(bx, by - 12, bx + 13, by - 11, WOOD[4]); R(bx, by - 1, bx + 13, by, WOOD[0])
        R(bx, by - 12, bx + 1, by, WOOD[1]); R(bx + 12, by - 12, bx + 13, by, WOOD[1])
        for i in range(11):
            P(bx + 1 + i, by - 2 - i, WOOD[1])


def barrel(x, y):
    R(x - 6, y - 15, x + 6, y, WOOD[2]); R(x - 6, y - 15, x - 4, y, WOOD[3]); R(x + 4, y - 15, x + 6, y, WOOD[1])
    ellipse(x, y - 15, 6, 3, WOOD[3]); ellipse(x, y - 15, 5, 2, WOOD[1])
    for yy in (y - 12, y - 4):
        R(x - 6, yy, x + 6, yy + 1, GREY[1])


def bollard(x, y):
    R(x - 3, y - 8, x + 3, y, DARKWOOD[1]); R(x - 3, y - 8, x - 2, y, DARKWOOD[3]); R(x - 4, y - 9, x + 4, y - 7, DARKWOOD[2])


def steam(x, y, n=3):
    for i in range(n):
        yy = y - i * 4
        xx = x + (1 if i % 2 else -1)
        for dx, dy in ((0, 0), (1, 0), (0, -1), (-1, -1)):
            if rnd.random() < .85:
                c = get(xx + dx, yy + dy)
                P(xx + dx, yy + dy, tuple(min(255, int(v * .45 + 210 * .55)) for v in c))


def sign_board(x0, y0, x1, y1, glyphs, color=GOLD, back=DARKWOOD):
    R(x0 - 1, y0 - 1, x1 + 1, y1 + 1, DARKWOOD[0]); R(x0, y0, x1, y1, back[2]); R(x0, y0, x1, y0 + 1, back[3])
    tx = (x0 + x1) // 2 - 6 * len(glyphs) - (len(glyphs) - 1)
    for i, g in enumerate(glyphs):
        text(tx + i * 13, y0 + (y1 - y0 - 12) // 2, g, color[2], color[3])


# ======================= what's in the map =======================
WALK = np.zeros((H // CELL, W // CELL), bool)
PROPS = []   # (Layer, base_y, overlay)
DOORS = []   # {x, y, w, h, to, label, icon}


def walk(x0, y0, x1, y1, ok=True):
    """Marks the cells whose centre is inside the box (map px) as walkable (or not)."""
    for cy in range(H // CELL):
        for cx in range(W // CELL):
            px, py = cx * CELL + CELL / 2, cy * CELL + CELL / 2
            if x0 <= px < x1 and y0 <= py < y1:
                WALK[cy, cx] = ok


@contextmanager
def prop(x0, y0, x1, y1, base=None, block=None, overlay=False):
    """A thing people walk around: drawn on its own layer; `block` (map px box) can't be walked on."""
    L = Layer(x0, y0, x1 - x0, y1 - y0)
    with on(L):
        yield L
    PROPS.append((L, y1 if base is None else base, overlay))
    if block:
        walk(*block, ok=False)


GROUND = Layer(0, 0, W, H, opaque=True)
CUR = GROUND  # what is drawn outside a prop goes on the ground


def street():
    with on(GROUND):
        roof_top(0, 0, W, 22, GREY)
        ridge(0, W, 18, DARKWOOD)
        # paving
        R(0, 148, W, 292, STONE[0])
        y, row = 148, 0
        while y < 292:
            h = 6 if row % 2 else 7
            x = -rnd.randrange(0, 12)
            while x < W:
                w = rnd.choice([10, 12, 13, 14, 16])
                c = rnd.choice([STONE[1], STONE[2], STONE[2], STONE[2], STONE[3]])
                k = STONE.index(c)
                R(x + 1, y + 1, x + w, y + h, c)
                R(x + 1, y + 1, x + w, y + 2, STONE[min(4, k + 1)])
                R(x + w - 1, y + 2, x + w, y + h, STONE[max(0, k - 1)])
                if rnd.random() < .15:
                    P(x + rnd.randrange(2, w - 1), y + rnd.randrange(2, h), STONE[0])
                x += w
            y += h
            row += 1
    walk(0, 152, W, 290)


def square():
    """The middle of the street: a round of warm stone with the wishing tree, and two market carts."""
    cx, cy = 512, 222
    with on(GROUND):
        for r in range(54, 0, -1):
            c = WARMSTONE[2] if (r // 6) % 2 else WARMSTONE[3]
            ellipse(cx, cy, r, int(r * .62), WARMSTONE[1] if r == 54 else c)
        for a in range(0, 360, 15):
            import math
            x = cx + int(math.cos(math.radians(a)) * 50); y = cy + int(math.sin(math.radians(a)) * 31)
            P(x, y, WARMSTONE[0])
        shadow(cx, cy + 6, 40, 12, 90)
    with prop(cx - 46, cy - 92, cx + 47, cy + 12, base=cy + 8, block=(cx - 10, cy - 4, cx + 10, cy + 10)):
        wishing_tree(cx, cy + 8)
    with prop(110, 196, 190, 252, base=250, block=(112, 236, 188, 252)):
        with on(GROUND):
            shadow(150, 249, 38, 4)
        lantern_cart(150, 250)
    with prop(820, 190, 912, 254, base=252, block=(826, 238, 906, 254)):
        with on(GROUND):
            shadow(866, 251, 40, 4)
        umbrella_stall(866, 252)
    for x in (24, 1000):
        with prop(x - 9, 228, x + 10, 260, block=(x - 7, 252, x + 8, 260)):
            with on(GROUND):
                shadow(x, 259, 9, 2)
            stone_lantern(x, 259)



def mine(cx, y):
    """La boca de las vías: stairs down into the tunnels under the city, a timber frame with its sign, the rails coming
    up out of the dark and a mine cart parked by them. Opens Las vías del Sótano (/plaza/vias)."""
    with on(GROUND):
        shadow(cx, y - 14, 32, 20, 70)
        R(cx - 27, y - 33, cx + 27, y + 1, STONE[3]); R(cx - 27, y - 33, cx + 27, y - 32, STONE[4])
        R(cx - 24, y - 30, cx + 24, y - 2, (16, 12, 18))
        for i in range(7):  # the steps, darker the deeper they go
            k = i / 6
            c = tuple(int(a + (b - a) * k) for a, b in zip((112, 104, 116), (22, 18, 26)))
            yy = y - 3 - i * 4
            R(cx - 23, yy - 3, cx + 23, yy, c)
            R(cx - 23, yy - 3, cx + 23, yy - 2, tuple(min(255, v + 22) for v in c))
        # the rails, up the stairs and out onto the street
        for rx in (cx - 7, cx + 6):
            R(rx, y - 30, rx + 1, y + 20, (150, 150, 164)); R(rx + 1, y - 30, rx + 2, y + 20, (90, 90, 104))
        for sy in range(y + 2, y + 20, 4):
            R(cx - 11, sy, cx + 11, sy + 2, WOOD[1])
        light(cx, y - 18, 34, (255, 150, 70), .55)
    with prop(cx - 34, y - 74, cx + 34, y - 26, base=y - 30):
        for px in (cx - 27, cx + 24):  # the timber frame
            R(px, y - 66, px + 4, y - 30, WOOD[2]); R(px, y - 66, px + 1, y - 30, WOOD[3]); R(px + 3, y - 66, px + 4, y - 30, WOOD[0])
        R(cx - 31, y - 70, cx + 31, y - 64, WOOD[2]); R(cx - 31, y - 70, cx + 31, y - 69, WOOD[4]); R(cx - 31, y - 65, cx + 31, y - 64, WOOD[0])
        sign_board(cx - 15, y - 61, cx + 15, y - 49, "隧道")
    lantern(cx - 25, y - 64, 1); lantern(cx + 26, y - 64, 1)
    with prop(cx + 30, y - 12, cx + 56, y + 10, base=y + 8, block=(cx + 30, y - 6, cx + 56, y + 9)):
        with on(GROUND):
            shadow(cx + 43, y + 8, 14, 3)
        # a mine cart, seen from above and a little in front
        R(cx + 31, y - 10, cx + 55, y + 6, DARKWOOD[0])
        R(cx + 32, y - 9, cx + 54, y + 5, WOOD[2])
        R(cx + 34, y - 7, cx + 52, y - 1, (30, 24, 28))
        for gx in range(cx + 35, cx + 52, 4):
            R(gx, y - 6, gx + 2, y - 3, (60, 56, 64))
        R(cx + 32, y + 1, cx + 54, y + 2, (40, 40, 48)); R(cx + 32, y - 9, cx + 54, y - 8, (40, 40, 48))
        for wx in (cx + 33, cx + 51):
            R(wx, y + 5, wx + 3, y + 9, (22, 22, 28))
        P(cx + 33, y - 8, GOLD[2]); P(cx + 53, y - 8, GOLD[2])
    walk(cx - 27, y - 33, cx + 27, y - 4, ok=False)
    DOORS.append({"x": cx - 22, "y": y - 6, "w": 44, "h": 10, "to": "/plaza/vias", "label": "Las vías del Sótano", "icon": "🛤️"})


def wishing_tree(x, y):
    """An old plum tree full of blossom, with red wish ribbons."""
    R(x - 4, y - 34, x + 4, y, WOOD[1]); R(x - 4, y - 34, x - 2, y, WOOD[2]); R(x + 2, y - 30, x + 4, y, WOOD[0])
    R(x - 7, y - 3, x + 7, y, WOOD[1])
    for i in range(14):
        P(x - 4 - i, y - 30 - i // 2, WOOD[1]); P(x - 4 - i, y - 31 - i // 2, WOOD[1])
        P(x + 4 + i, y - 34 - i // 3, WOOD[1]); P(x + 4 + i, y - 35 - i // 3, WOOD[1])
    PINK = [(120, 50, 80), (180, 80, 120), (226, 128, 160), (246, 176, 196), (255, 220, 228)]
    blobs = [(-26, -44, 16, 10), (24, -48, 18, 11), (-6, -62, 22, 13), (-30, -62, 12, 8), (30, -66, 12, 8), (2, -78, 14, 8), (-14, -46, 10, 7), (12, -40, 10, 6)]
    for dx, dy, rx, ry in blobs:
        ellipse(x + dx, y + dy + 2, rx + 1, ry + 1, PINK[0])
    for dx, dy, rx, ry in blobs:
        ellipse(x + dx, y + dy, rx, ry, PINK[1]); ellipse(x + dx - 2, y + dy - 2, rx - 3, ry - 3, PINK[2])
        for k in range(rx // 2):
            P(x + dx - rx + 4 + 2 * k, y + dy - ry + 3 + (k % 3), PINK[3])
        P(x + dx - 3, y + dy - ry + 2, PINK[4])
    for dx, dy in ((-30, -34), (-18, -36), (20, -38), (32, -50), (-36, -52), (8, -32), (-8, -34)):
        R(x + dx, y + dy, x + dx + 1, y + dy + 7, RED[3]); P(x + dx, y + dy + 7, RED[2])
        R(x + dx, y + dy, x + dx + 1, y + dy + 7, (120, 30, 20), emi=True)
    for i in range(30):  # petals on the ground
        P(x + rnd.randrange(-40, 40), y + rnd.randrange(-6, 8), PINK[3])


def lantern_cart(x, y):
    """A wooden cart selling paper lanterns."""
    R(x - 34, y - 18, x + 34, y - 8, WOOD[2]); R(x - 34, y - 18, x + 34, y - 17, WOOD[4]); R(x - 34, y - 9, x + 34, y - 8, WOOD[0])
    for wx in (x - 22, x + 22):
        ellipse(wx, y - 5, 6, 6, DARKWOOD[1]); ellipse(wx, y - 5, 4, 4, WOOD[2]); P(wx, y - 5, DARKWOOD[0])
    R(x + 34, y - 14, x + 40, y - 12, WOOD[1])
    for px in (x - 32, x + 31):
        R(px, y - 50, px + 2, y - 18, WOOD[1])
    R(x - 34, y - 52, x + 34, y - 49, WOOD[3]); R(x - 34, y - 52, x + 34, y - 51, WOOD[4])
    for i, lx in enumerate(range(x - 26, x + 28, 10)):
        c = [LANTERN, [(150, 110, 30), (230, 180, 60), (255, 214, 110), (255, 240, 180)], [(40, 80, 120), (70, 130, 190), (120, 180, 230), (190, 220, 250)]][i % 3]
        R(lx, y - 49, lx + 1, y - 46, DARKWOOD[0])
        ellipse(lx, y - 41, 4, 5, c[1]); ellipse(lx - 1, y - 42, 2, 3, c[2]); ellipse(lx, y - 41, 4, 5, c[2], emi=True)
        R(lx - 2, y - 46, lx + 3, y - 45, DARKWOOD[0]); R(lx - 2, y - 36, lx + 3, y - 35, DARKWOOD[0])
    for i, lx in enumerate(range(x - 28, x + 30, 8)):  # more on the cart
        c = [(204, 82, 56), (230, 180, 60), (120, 180, 230)][i % 3]
        ellipse(lx, y - 22, 3, 4, c); P(lx - 1, y - 23, tuple(min(255, v + 50) for v in c))
    light(x, y - 40, 50, (255, 160, 80), .8)


def umbrella_stall(x, y):
    """Paper umbrellas, open and closed."""
    R(x - 38, y - 14, x + 38, y - 4, WOOD[2]); R(x - 38, y - 14, x + 38, y - 13, WOOD[4]); R(x - 38, y - 5, x + 38, y - 4, WOOD[0])
    for lx in (x - 36, x + 34):
        R(lx, y - 4, lx + 2, y, DARKWOOD[1])
    cols = [((190, 50, 50), (230, 100, 80)), ((40, 110, 150), (90, 160, 200)), ((220, 170, 60), (250, 210, 110))]
    for i, (ux, uy, r) in enumerate(((x - 22, y - 30, 16), (x + 4, y - 40, 18), (x + 26, y - 28, 14))):
        dark, lite = cols[i % 3]
        R(ux, uy, ux + 1, y - 14, DARKWOOD[1])
        for k in range(r, 0, -1):
            ellipse(ux, uy, k, int(k * .45), lite if (k // 3) % 2 else dark)
        for a in range(8):
            import math
            P(ux + int(math.cos(a * .785) * (r - 1)), uy + int(math.sin(a * .785) * (r - 1) * .45), DARKWOOD[1])
        P(ux, uy, GOLD[3])
    for i, ux in enumerate(range(x - 30, x + 34, 7)):  # closed ones on the table
        dark, lite = cols[i % 3]
        R(ux, y - 22, ux + 3, y - 14, dark); R(ux, y - 22, ux + 1, y - 14, lite)


# ---------------- the shops along the street ----------------
def tailor(x0, x1):
    """The tailor's: fabric rolls and a dummy. Opens the avatar shop."""
    with on(GROUND):
        planks_v(x0, 22, x1, 150, WOOD)
        R(x0, 22, x1, 26, DARKWOOD[1])
        lattice(x0 + 10, 34, x0 + 30, 50, DARKWOOD[1])
        lattice(x1 - 32, 34, x1 - 12, 50, DARKWOOD[1])
        for i, yy in enumerate(range(58, 76)):  # blue cloth awning
            R(x0 - 2, yy, x1 + 2 + i // 3, yy + 1, [(40, 70, 104), (52, 92, 130), (70, 116, 150)][(i // 2) % 3 if i < 16 else 0])
        for x in range(x0, x1 + 6, 6):
            R(x, 58, x + 1, 76, (30, 52, 80))
        R(x0 - 2, 76, x1 + 6, 78, (24, 36, 60))
        for x in range(x0 + 2, x1 + 4, 6):
            R(x, 78, x + 3, 80, (52, 92, 130)); P(x + 1, 80, (40, 70, 104))
        R(x0, 80, x1, 82, (14, 12, 20))
        R(x0 + 4, 84, x1 - 4, 140, DARKWOOD[0])
        R(x0 + 8, 90, x1 - 8, 140, (110, 72, 50))
        # rolls of fabric on shelves
        for sy in (100, 118):
            R(x0 + 8, sy + 6, x1 - 8, sy + 7, WOOD[1])
            for i, x in enumerate(range(x0 + 10, x1 - 12, 7)):
                c = [(190, 60, 60), (60, 110, 180), (230, 200, 90), (90, 150, 90), (160, 90, 190), (236, 236, 230)][(i + sy) % 6]
                R(x, sy, x + 6, sy + 6, c); R(x, sy, x + 6, sy + 1, tuple(min(255, v + 40) for v in c)); P(x + 5, sy + 3, OUT)
        # the dummy
        dx = x1 - 22
        R(dx - 4, 124, dx + 4, 136, (196, 64, 60)); R(dx - 4, 124, dx - 3, 136, (230, 100, 90))
        ellipse(dx, 121, 3, 3, (200, 180, 150)); R(dx, 136, dx + 1, 142, DARKWOOD[1])
        light((x0 + x1) // 2, 112, 54, (255, 150, 80), 1.0)
        planks_h(x0, 140, x1, 152, WOOD)
        R(x0, 152, x1, 154, DARKWOOD[0])
        sign_board((x0 + x1) // 2 - 12, 40, (x0 + x1) // 2 + 12, 54, "衣")
    lantern(x1 - 8, 86, 0)
    with prop(x0 + 2, 126, x0 + 20, 156, block=(x0 + 2, 146, x0 + 20, 156)):
        pine(x0 + 11, 154)
    DOORS.append({"x": x0 + 24, "y": 150, "w": x1 - x0 - 30, "h": 14, "to": "/ciudad/avatar", "label": "Sastrería", "icon": "👘"})


def noodles(x0, x1):
    """The noodle stall (面汤): a bowl on the sign, a cook at the counter. Opens the ramen stall (/plaza/ramen)."""
    with on(GROUND):
        planks_v(x0, 22, x1, 150, DARKWOOD + [DARKWOOD[3]])
        planks_h(x0 - 4, 40, x1 + 4, 48, WOOD)
        R(x0 - 4, 48, x1 + 4, 50, DARKWOOD[0])
        for x in range(x0 - 2, x1 + 2, 7):
            R(x, 30, x + 2, 41, WOOD[3]); R(x + 1, 30, x + 2, 41, WOOD[2])
        R(x0 - 4, 28, x1 + 4, 31, WOOD[4]); R(x0 - 4, 30, x1 + 4, 31, WOOD[2])
        cx, cy = (x0 + x1) // 2, 64
        ellipse(cx, cy, 17, 15, OUT); ellipse(cx, cy, 16, 14, NAVY[1]); ellipse(cx, cy - 1, 15, 12, NAVY[2])
        ellipse(cx, cy + 3, 13, 8, (236, 232, 220)); ellipse(cx, cy + 1, 12, 4, (60, 36, 30)); ellipse(cx, cy + 1, 11, 3, (196, 120, 60))
        for x in range(cx - 9, cx + 9, 3):
            R(x, cy, x + 2, cy + 1, (248, 222, 150))
        ellipse(cx + 4, cy, 3, 2, (250, 250, 240)); P(cx + 4, cy, (250, 190, 40))
        R(cx - 7, cy - 1, cx - 4, cy + 1, (120, 160, 80))
        R(cx - 11, cy + 4, cx + 11, cy + 5, RED[2])
        for i in range(12):
            P(cx + 3 + i, cy - 10 + i // 2, WOOD[4]); P(cx + 4 + i, cy - 10 + i // 2, WOOD[4])
        R(cx - 17, cy - 1, cx - 15, cy + 2, GOLD[2]); R(cx + 15, cy - 1, cx + 17, cy + 2, GOLD[2])
        R(cx - 3, 48, cx + 3, 50, GOLD[1]); glow(cx - 2, 50, cx + 2, 51, (255, 230, 170))
        light(cx, cy, 40, (255, 200, 140), .5)
        eave(x0 + 10, 82, x1 - 10, 100, REDROOF, upturn=4)
        R(x0 + 6, 102, x1 - 6, 150, DARKWOOD[0])
        R(x0 + 10, 102, x1 - 10, 136, (120, 72, 48))
        n = (x1 - x0 - 20) // 31
        for i in range(n):
            x = x0 + 12 + i * 31
            R(x, 102, x + 29, 114, PAPER[2]); R(x, 102, x + 29, 114, (255, 236, 200), emi=True)
            R(x, 113, x + 29, 114, PAPER[0]); R(x + 29, 102, x + 31, 114, (40, 24, 24))
            text(x + 9, 102, "面" if i % 2 == 0 else "汤", RED[1], RED[2])
        ck = cx + 18
        R(ck - 4, 118, ck + 4, 126, (236, 196, 160)); R(ck - 4, 118, ck + 4, 119, (250, 218, 186))
        R(ck - 5, 115, ck + 5, 118, (240, 240, 236)); R(ck - 4, 112, ck + 4, 115, (240, 240, 236))
        P(ck - 2, 121, OUT); P(ck + 1, 121, OUT); R(ck - 1, 123, ck + 1, 124, (150, 70, 60))
        R(ck - 6, 126, ck + 6, 134, (240, 240, 236)); R(ck - 6, 126, ck - 5, 134, (210, 210, 206))
        R(x0 + 40, 124, x0 + 66, 130, GREY[1]); R(x0 + 40, 124, x0 + 66, 125, GREY[3])
        steam(x0 + 50, 122, 4); steam(x0 + 58, 120, 4)
        planks_h(x0 + 4, 134, x1 - 4, 142, WOOD)
        R(x0 + 4, 142, x1 - 4, 150, WOOD[1]); R(x0 + 4, 142, x1 - 4, 143, WOOD[0])
        for x in range(x0 + 8, x1 - 6, 10):
            R(x, 143, x + 1, 150, DARKWOOD[1])
        for x in (x0 + 26, x0 + 42, x1 - 30, x1 - 16):
            ellipse(x, 133, 4, 2, (236, 232, 220)); R(x - 3, 133, x + 3, 134, RED[2])
        light(cx, 122, 72, (255, 150, 80), 1.3)
        for x in (x0 + 2, x1 - 2):  # banners
            R(x, 84, x + 2, 156, DARKWOOD[0])
            bx = x - 6 if x > cx else x + 2
            R(bx, 96, bx + 6, 132, RED[2]); R(bx, 96, bx + 1, 132, RED[3]); R(bx, 131, bx + 6, 132, RED[1])
            ellipse(bx + 3, 101, 3, 3, PAPER[2]); R(bx + 2, 101, bx + 4, 102, RED[1])
            for yy in range(106, 128, 5):
                R(bx + 2, yy, bx + 5, yy + 3, PAPER[1])
    walk(x0, 150, x1, 158, False)  # the poles' feet
    for x in range(x0 + 26, x1 - 20, 28):  # stools
        with prop(x - 6, 148, x + 7, 165, block=(x - 5, 156, x + 6, 164)):
            with on(GROUND):
                shadow(x, 163, 6, 2)
            ellipse(x, 153, 5, 2, WOOD[3]); ellipse(x, 152, 5, 2, WOOD[4])
            R(x - 4, 154, x - 3, 162, WOOD[1]); R(x + 3, 154, x + 4, 162, WOOD[1]); R(x - 3, 158, x + 3, 159, WOOD[1])
    cx = (x0 + x1) // 2
    DOORS.append({"x": cx - 24, "y": 150, "w": 48, "h": 14, "to": "/plaza/ramen", "label": "Puesto de ramen", "icon": "🍜"})


def casino(x0, x1):
    """La Casa de la Suerte: two floors, red and gold, dice in the sign. Opens the casino."""
    cx = (x0 + x1) // 2
    with on(GROUND):
        roof_top(x0 - 8, 16, x1 + 8, 34, REDROOF)
        ridge(x0 - 8, x1 + 8, 14, DARKWOOD)
        R(x0, 34, x1, 92, (150, 36, 40))
        for x in range(x0, x1, 24):
            R(x, 34, x + 4, 92, DARKWOOD[2]); R(x, 34, x + 1, 92, DARKWOOD[3])
        R(x0, 34, x1, 38, DARKWOOD[1]); R(x0, 88, x1, 92, DARKWOOD[1])
        for x in range(x0 + 10, x1 - 20, 48):
            lattice(x, 46, x + 18, 64, DARKWOOD[1])
        # the round sign with 福 and two dice
        ellipse(cx, 62, 20, 20, GOLD[0]); ellipse(cx, 62, 19, 19, GOLD[2]); ellipse(cx, 62, 16, 16, (150, 20, 30))
        text(cx - 6, 55, "福", GOLD[3], (255, 230, 150))
        for dx in (-30, 24):
            R(cx + dx, 66, cx + dx + 8, 74, (246, 244, 236)); R(cx + dx, 66, cx + dx + 8, 67, (255, 255, 255))
            P(cx + dx + 2, 68, RED[1]); P(cx + dx + 5, 71, RED[1]); P(cx + dx + 4, 69, OUT)
        light(cx, 62, 44, (255, 200, 120), .6)
        eave(x0 + 2, 92, x1 - 2, 108, REDROOF, upturn=7)
        planks_v(x0, 110, x1, 150, DARKWOOD + [DARKWOOD[3]])
        sign_board(cx - 26, 110, cx + 26, 124, "赌坊")
        R(cx - 22, 126, cx + 22, 150, DARKWOOD[0])
        lattice(cx - 19, 128, cx - 1, 150, DARKWOOD[1], [(170, 60, 40), (255, 140, 70), (255, 190, 110)], (120, 40, 20))
        lattice(cx + 1, 128, cx + 19, 150, DARKWOOD[1], [(170, 60, 40), (255, 140, 70), (255, 190, 110)], (120, 40, 20))
        for x in (x0 + 10, x1 - 38):
            lattice(x, 122, x + 28, 140, DARKWOOD[1])
        light(cx, 140, 64, (255, 140, 70), 1.0)
        R(cx - 30, 150, cx + 30, 154, STONE[3]); R(cx - 30, 150, cx + 30, 151, STONE[4])
    lantern(x0 + 6, 110, 1); lantern(x1 - 6, 110, 1)
    for x, f in ((cx - 34, 1), (cx + 34, -1)):
        with prop(x - 6, 136, x + 7, 155, block=(x - 6, 146, x + 7, 156)):
            stone_lion(x, 154, f)
    DOORS.append({"x": cx - 24, "y": 150, "w": 48, "h": 14, "to": "/casino", "label": "Casa de la Suerte", "icon": "🎲"})


def teahouse(x0, x1):
    cx = (x0 + x1) // 2
    with on(GROUND):
        roof_top(x0 - 8, 16, x1 + 8, 36, GREY)
        ridge(x0 - 8, x1 + 8, 14, GREY)
        R(x0, 36, x1, 92, PLASTER[2])
        for x in (x0, x0 + 46, x1 - 52, x1 - 6):
            R(x, 36, x + 6, 92, WOOD[1]); R(x, 36, x + 1, 92, WOOD[2])
        R(x0, 36, x1, 40, WOOD[1]); R(x0, 64, x1, 67, WOOD[2]); R(x0, 64, x1, 65, WOOD[3]); R(x0, 88, x1, 92, WOOD[1])
        R(x0 + 6, 40, x1 - 6, 42, PLASTER[0])
        lattice(x0 + 14, 46, x0 + 38, 60, WOOD[1]); lattice(x1 - 40, 46, x1 - 16, 60, WOOD[1])
        for wx in (x0 + 14, x1 - 40):
            R(wx - 2, 44, wx + 26, 46, GREY[1]); R(wx - 2, 44, wx + 26, 45, GREY[3])
        sx0, sx1, sy0, sy1 = cx - 41, cx + 41, 42, 86
        R(sx0 - 2, sy0 - 2, sx1 + 2, sy1 + 2, GOLD[0]); R(sx0 - 1, sy0 - 1, sx1 + 1, sy1 + 1, GOLD[2])
        R(sx0, sy0, sx1, sy1, NAVY[1]); R(sx0, sy0 + 27, sx1, sy1, NAVY[2])
        for _ in range(22):
            P(rnd.randrange(sx0 + 2, sx1 - 2), rnd.randrange(sy0 + 2, sy0 + 24), (230, 230, 200))
        ellipse(sx0 + 18, sy0 + 14, 8, 8, (250, 230, 160)); ellipse(sx0 + 21, sy0 + 12, 7, 7, NAVY[1])
        px, py = cx - 5, 72
        ellipse(px, py, 12, 9, (226, 230, 214)); ellipse(px - 2, py - 2, 9, 6, (246, 248, 236))
        R(px - 12, py + 4, px + 12, py + 5, (170, 180, 168))
        R(px - 4, py - 11, px + 4, py - 8, (206, 210, 196)); R(px - 1, py - 13, px + 1, py - 11, RED[2])
        for i in range(7):
            P(px + 11 + i, py - 2 - i // 2, (206, 210, 196)); P(px + 11 + i, py - 1 - i // 2, (206, 210, 196))
        R(px - 16, py - 5, px - 13, py + 3, (206, 210, 196)); R(px - 14, py - 6, px - 11, py - 5, (206, 210, 196))
        for i in range(5):
            P(px - 5 + i * 3, py, RED[2]); P(px - 4 + i * 3, py + 1, RED[3])
        for dx, dy in ((19, -6), (21, -9), (19, -12), (22, -15), (20, -18)):
            P(px + dx, py + dy, (220, 224, 230)); P(px + dx + 1, py + dy, (180, 190, 210))
        text(sx1 - 15, sy0 + 4, "月", GOLD[3], (255, 230, 150)); text(sx1 - 15, sy0 + 18, "茶", GOLD[3], (255, 230, 150))
        for x in (sx0 + 6, sx1 - 7):
            R(x, 36, x + 1, sy0 - 2, GREY[0])
        light(cx, sy1 + 4, 52, (255, 210, 150), .55)
        light(x0 + 26, 54, 30, (255, 170, 90), .5); light(x1 - 28, 54, 30, (255, 170, 90), .5)
        eave(x0 + 2, 92, x1 - 2, 108, GREY, upturn=7)
        planks_v(x0, 110, x1, 150, WOOD)
        for x in (x0, x0 + 46, x1 - 52, x1 - 6):
            R(x, 110, x + 6, 150, DARKWOOD[2]); R(x, 110, x + 1, 150, WOOD[2])
        sign_board(cx - 27, 110, cx + 27, 124, "茶馆")
        lattice(x0 + 12, 122, x0 + 40, 140, DARKWOOD[1]); lattice(x1 - 46, 122, x1 - 18, 140, DARKWOOD[1])
        R(cx - 27, 124, cx + 27, 150, DARKWOOD[0])
        lattice(cx - 24, 127, cx - 2, 150, DARKWOOD[1]); lattice(cx + 2, 127, cx + 24, 150, DARKWOOD[1])
        R(cx - 1, 126, cx + 1, 150, DARKWOOD[1])
        light(cx, 140, 60, (255, 160, 80), .85)
        light(x0 + 26, 132, 34, (255, 160, 80), .5); light(x1 - 32, 132, 34, (255, 160, 80), .5)
        R(cx - 39, 150, cx + 39, 154, STONE[3]); R(cx - 39, 150, cx + 39, 151, STONE[4])
        # menu board
        mx, my = x0 + 18, 142
        R(mx, my, mx + 24, my + 18, DARKWOOD[1]); R(mx + 1, my + 1, mx + 23, my + 17, (30, 44, 38))
        for i, yy in enumerate(range(my + 4, my + 16, 4)):
            R(mx + 3, yy, mx + 12 + (i * 3) % 6, yy + 1, (210, 214, 200)); R(mx + 16, yy, mx + 21, yy + 1, (230, 200, 120))
    walk(x0 + 16, 150, x0 + 44, 162, False)
    lantern(x0 + 6, 110, 1); lantern(x1 - 6, 110, 1)
    for x, f in ((cx - 37, 1), (cx + 37, -1)):
        with prop(x - 6, 136, x + 7, 155, block=(x - 6, 146, x + 7, 156)):
            stone_lion(x, 154, f)
    for x in (x0 + 52, x1 - 56):
        with prop(x - 6, 126, x + 7, 151, block=(x - 5, 144, x + 6, 152)):
            pine(x, 150)
    DOORS.append({"x": cx - 24, "y": 150, "w": 48, "h": 14, "to": "/plaza/te", "label": "Casa de té", "icon": "🍵"})


def dumplings(x0, x1):
    with on(GROUND):
        planks_v(x0, 22, x1, 150, DARKWOOD + [DARKWOOD[3]])
        lattice(x0 + 14, 40, x0 + 38, 58, DARKWOOD[1])
        for yy in range(80, 96):
            for x in range(x0 - 2, x1 + 2):
                stripe = ((x - x0 + (yy - 80) // 3) // 8) % 2
                P(x, yy, [(206, 196, 170), (190, 64, 52)][stripe] if yy < 94 else (150, 44, 40))
        for x in range(x0, x1, 8):
            R(x, 96, x + 4, 99, (206, 196, 170)); R(x + 4, 96, x + 8, 99, (190, 64, 52))
        R(x0 - 2, 99, x1 + 2, 101, (16, 12, 20))
        for x in (x0 + 4, x1 - 6):
            R(x, 99, x + 2, 152, DARKWOOD[1])
        R(x0 + 2, 104, x1 - 2, 150, DARKWOOD[0])
        R(x0 + 6, 104, x1 - 6, 132, (112, 68, 46))
        light((x0 + x1) // 2, 120, 56, (255, 150, 80), 1.2)
        planks_h(x0, 130, x1, 138, WOOD)
        R(x0, 138, x1, 150, WOOD[1])
        for i, x in enumerate(range(x0 + 14, x1 - 10, 18)):
            for k in range(3 - (i % 2)):
                yy = 128 - k * 5
                ellipse(x, yy, 8, 3, WOOD[4]); R(x - 7, yy, x + 7, yy + 3, WOOD[3]); R(x - 7, yy + 2, x + 7, yy + 3, WOOD[2])
            ellipse(x, 128 - (3 - (i % 2)) * 5 + 3, 6, 2, WOOD[5])
            steam(x, 118 - (3 - (i % 2)) * 5, 5)
    lantern(x0, 102, 0)
    with prop(x0 + 2, 140, x1 - 2, 160, block=(x0 + 2, 150, x1 - 2, 160)):  # baskets of fruit
        for x in range(x0 + 8, x1 - 12, 12):
            with on(GROUND):
                shadow(x + 4, 159, 8, 2)
            ellipse(x + 4, 152, 6, 3, WOOD[2]); R(x - 2, 152, x + 10, 158, WOOD[1]); R(x - 2, 152, x + 10, 153, WOOD[3])
            for fx in range(0, 10, 3):
                c = [(250, 150, 40), (240, 210, 70), (120, 170, 70)][(x // 12) % 3]
                P(x + fx, 150, c); P(x + fx + 1, 150, c); P(x + fx, 149, tuple(min(255, v + 40) for v in c))


def temple(x0, x1):
    """El Templo de la Fortuna: red pillars, a curved roof and the incense burner. Opens the gacha."""
    cx = (x0 + x1) // 2
    with on(GROUND):
        R(x0, 0, x1, 30, GREY[0])
        roof_top(x0 + 6, 0, x1 - 6, 30, (GOLD[0], GOLD[1], GOLD[2], GOLD[3], (250, 230, 160)))
        ridge(x0 + 6, x1 - 6, 2, RED)
        # a second roof, the big curved one
        R(x0 + 6, 30, x1 - 6, 60, (60, 40, 36))
        for x in range(x0 + 10, x1 - 10, 14):
            lattice(x, 36, x + 8, 54, DARKWOOD[1], [(170, 120, 50), (240, 190, 90), (255, 220, 140)], (120, 70, 20))
        eave(x0 + 8, 60, x1 - 8, 84, (GOLD[0], GOLD[1], GOLD[2], GOLD[3], (250, 230, 160)), upturn=9)
        R(x0 + 4, 86, x1 - 4, 92, RED[1]); R(x0 + 4, 86, x1 - 4, 87, RED[3])
        for x in range(x0 + 8, x1 - 8, 12):
            R(x, 88, x + 6, 91, GOLD[2])
        # the hall: dark inside, red pillars, gold doors
        R(x0 + 8, 92, x1 - 8, 150, (40, 22, 26))
        R(cx - 30, 104, cx + 30, 150, (90, 30, 30))
        for x in range(cx - 28, cx + 28, 14):
            R(x, 106, x + 12, 150, GOLD[1]); R(x, 106, x + 12, 107, GOLD[3])
            for yy in range(110, 148, 6):
                R(x + 2, yy, x + 10, yy + 3, GOLD[0])
        glow(cx - 8, 112, cx + 8, 128, (240, 200, 110), (255, 230, 150))   # the altar light
        text(cx - 6, 113, "运", RED[1], RED[2])
        light(cx, 120, 70, (255, 190, 90), 1.1)
        for x in (x0 + 12, x0 + 44, x1 - 52, x1 - 20):
            R(x, 92, x + 8, 150, RED[2]); R(x, 92, x + 2, 150, RED[3]); R(x + 6, 92, x + 8, 150, RED[1])
            R(x - 1, 146, x + 9, 150, STONE[2])
        sign_board(cx - 20, 92, cx + 20, 104, "福运", GOLD, DARKWOOD)
        # steps
        for i, yy in enumerate(range(150, 160, 3)):
            R(x0 + 4 + i * 2, yy, x1 - 4 - i * 2, yy + 3, STONE[3 - i % 2]); R(x0 + 4 + i * 2, yy, x1 - 4 - i * 2, yy + 1, STONE[4])
    lantern(x0 + 30, 92, 1); lantern(x1 - 30, 92, 1)
    # the incense burner in front
    bx, by = cx, 196
    with prop(bx - 14, 160, bx + 15, by + 2, block=(bx - 14, by - 10, bx + 15, by + 2)):
        with on(GROUND):
            shadow(bx, by, 14, 3)
        R(bx - 10, by - 6, bx + 10, by, (70, 60, 50)); R(bx - 12, by - 14, bx + 12, by - 6, (110, 90, 60))
        R(bx - 12, by - 14, bx - 10, by - 6, (150, 126, 80)); R(bx - 13, by - 16, bx + 13, by - 14, (150, 126, 80))
        for dx in (-9, 8):
            R(bx + dx, by - 3, bx + dx + 2, by + 1, (60, 50, 40))
        for i, dx in enumerate((-4, 0, 4)):
            R(bx + dx, by - 22, bx + dx + 1, by - 16, (190, 70, 40))
            EP(bx + dx, by - 22, (255, 120, 60)); P(bx + dx, by - 22, (255, 160, 80))
            for k in range(3):
                P(bx + dx + (k % 2), by - 25 - k * 3, (190, 190, 200))
        light(bx, by - 18, 30, (255, 130, 60), .6)
    DOORS.append({"x": cx - 30, "y": 150, "w": 60, "h": 14, "to": "/gacha", "label": "Templo de la Fortuna", "icon": "🏮"})


# ---------------- terraces ----------------
STAIRS_UP = [(176, 216), (500, 548), (842, 890)]      # street <-> terraces
STAIRS_DOWN = [(296, 344), (690, 738)]               # terraces <-> harbour


def terraces():
    with on(GROUND):
        # the wall between the street and the terraces, with stairs
        R(0, 290, W, 304, WARMSTONE[1])
        for x in range(0, W, 18):
            off = 9 if (x // 18) % 2 else 0
            R(x, 290, x + 17, 296, WARMSTONE[2]); R(x + off // 2, 297, x + off // 2 + 17, 303, WARMSTONE[2])
            R(x, 290, x + 17, 291, WARMSTONE[4])
        R(0, 303, W, 306, (20, 16, 22))
        planks_h(0, 306, W, 428, DECK, h=5)
        for x0, x1 in STAIRS_UP:
            for i, yy in enumerate(range(286, 308, 4)):
                R(x0, yy, x1, yy + 4, WARMSTONE[3 - (i % 2)]); R(x0, yy, x1, yy + 1, WARMSTONE[4])
            R(x0 - 3, 284, x0, 308, WARMSTONE[0]); R(x1, 284, x1 + 3, 308, WARMSTONE[0])
    walk(0, 306, W, 426)
    for x0, x1 in STAIRS_UP:
        walk(x0, 284, x1, 308)
    # lantern posts along the wall with strings between them (the strings are always on top)
    posts = [8, 120, 260, 400, 620, 760, 940, 1016]
    for x in posts:
        if any(a - 6 < x < b + 6 for a, b in STAIRS_UP):
            continue
        with prop(x - 4, 262, x + 5, 312, base=311, block=(x - 4, 304, x + 5, 314)):
            with on(GROUND):
                shadow(x, 311, 5, 2)
            R(x - 1, 270, x + 2, 311, DARKWOOD[1]); R(x - 1, 270, x, 311, WOOD[2])
            R(x - 3, 268, x + 4, 271, DARKWOOD[0]); R(x - 3, 268, x + 4, 269, WOOD[3])
    with prop(0, 262, W, 290, overlay=True):
        good = [x for x in posts if not any(a - 6 < x < b + 6 for a, b in STAIRS_UP)]
        for a, b in zip(good, good[1:]):
            string(a, 269, b, 269, 10, max(3, (b - a) // 20), [YEL, RLN])
    # benches, trees and stone lanterns
    for bx, by in ((60, 340), (340, 340), (650, 340), (960, 340), (180, 400), (820, 400)):
        with prop(bx - 2, by - 12, bx + 43, by + 5, block=(bx, by - 6, bx + 41, by + 3)):
            with on(GROUND):
                shadow(bx + 20, by + 2, 22, 3, 70)
            bench(bx, by)
    for x, y in ((250, 380), (470, 420), (600, 380), (1000, 420), (20, 420)):
        with prop(x - 28, y - 62, x + 28, y + 2, block=(x - 4, y - 6, x + 5, y + 2)):
            with on(GROUND):
                shadow(x, y, 18, 4, 80)
            pine(x, y, big=True)
    for x, y in ((140, 340), (440, 340), (560, 340), (900, 340), (520, 420)):
        with prop(x - 9, y - 31, x + 10, y + 1, block=(x - 7, y - 6, x + 8, y + 1)):
            with on(GROUND):
                shadow(x, y, 9, 2)
            stone_lantern(x, y)
    # railing at the bottom of the terraces, open where the stairs go down
    edges = [0] + [v for s in STAIRS_DOWN for v in s] + [W]
    for a, b in zip(edges[::2], edges[1::2]):
        with prop(a, 412, b, 432, base=431, block=(a, 424, b, 432)):
            R(a, 418, b, 420, WOOD[3]); R(a, 418, b, 419, WOOD[4])
            R(a, 424, b, 426, WOOD[2])
            for x in range(a + 2, b - 1, 12):
                R(x, 416, x + 3, 431, WOOD[2]); R(x, 416, x + 1, 431, WOOD[4]); R(x - 1, 415, x + 4, 417, WOOD[1])
    with on(GROUND):
        for x0, x1 in STAIRS_DOWN:
            for i, yy in enumerate(range(426, 446, 4)):
                R(x0, yy, x1, yy + 4, DECK[3 - (i % 2)]); R(x0, yy, x1, yy + 1, DECK[4])
    for x0, x1 in STAIRS_DOWN:
        walk(x0, 424, x1, 448)


# ---------------- the harbour ----------------
PIERS = [(298, 346, 610), (692, 740, 590)]


def harbour():
    with on(GROUND):
        R(0, 428, W, 446, WARMSTONE[0])
        for x in range(0, W, 24):
            for y, off in ((432, 0), (444, 12)):
                R(x + off, y, x + off + 23, y + 11, WARMSTONE[2 + (x // 24 + y) % 2]); R(x + off, y, x + off + 23, y + 1, WARMSTONE[4])
        R(0, 428, W, 432, (24, 18, 22))
        for x0, x1 in STAIRS_DOWN:
            for i, yy in enumerate(range(426, 446, 4)):
                R(x0, yy, x1, yy + 4, DECK[3 - (i % 2)]); R(x0, yy, x1, yy + 1, DECK[4])
        # quay edge
        for x in range(0, W, 16):
            R(x, 456, x + 16, 466, STONE[2]); R(x, 456, x + 16, 457, STONE[4]); R(x + 15, 456, x + 16, 466, STONE[0])
            R(x, 465, x + 16, 466, STONE[0])
        # water
        R(0, 466, W, H, WATER[1])
        A = np.asarray(GROUND.alb).copy()
        for y in range(466, H):
            for x in range(0, W):
                n = (x * 7 + y * 13 + (x * y) % 11) % 37
                if n == 0:
                    A[y, x:x + 4, :3] = WATER[2]
                elif n == 5 and y % 3 == 0:
                    A[y, x:x + 2, :3] = WATER[0]
        GROUND.alb = Image.fromarray(A); GROUND.D = ImageDraw.Draw(GROUND.alb)
        for _ in range(220):
            x, y = rnd.randrange(0, W), rnd.randrange(476, H)
            R(x, y, x + rnd.randrange(3, 8), y + 1, WATER[3])
        R(0, 466, W, 470, WATER[0])
        # piers
        for x0, x1, y1 in PIERS:
            planks_v(x0, 456, x1, y1, DECK, w=6)
            R(x0 - 2, 456, x0, y1, DARKWOOD[0]); R(x1, 456, x1 + 2, y1, DARKWOOD[0])
            R(x0 - 2, y1, x1 + 2, y1 + 3, DARKWOOD[0]); R(x0 - 2, y1 + 3, x1 + 2, y1 + 5, WATER[0])
            for y in range(480, y1, 34):
                R(x0 - 5, y, x0 - 1, y + 9, DARKWOOD[1]); R(x1 + 1, y, x1 + 5, y + 9, DARKWOOD[1])
                R(x0 - 5, y + 9, x0 - 1, y + 11, WATER[0]); R(x1 + 1, y + 9, x1 + 5, y + 11, WATER[0])
        # reflections of the lights, only seen at night
        for x in range(20, W, 19):
            for k in range(5):
                yy = 476 + k * 4 + (x % 3)
                if not any(a - 6 < x < b + 6 for a, b, _ in PIERS):
                    R(x - 1 + (k % 2), yy, x + 2 - (k % 2), yy + 1, (150, 90, 40) if k < 3 else (90, 50, 30), emi=True)
    walk(0, 428, W, 462)
    for x0, x1, y1 in PIERS:
        walk(x0, 456, x1, y1)
    # boats (on the ground layer: nobody walks in front of them)
    with on(GROUND):
        boat(60, 230, 520)
        boat(820, 980, 560, roof=False)
    for x in (40, 240, 460, 610, 880):
        with prop(x - 5, 444, x + 5, 462, block=(x - 4, 452, x + 4, 462)):
            bollard(x, 460)
    with prop(110, 422, 160, 452, block=(110, 438, 150, 452)):
        crates(112, 450)
    with prop(560, 426, 590, 452, block=(564, 440, 586, 452)):
        barrel(568, 450); barrel(580, 448)
    with prop(930, 426, 990, 452, block=(930, 440, 990, 452)):
        crates(934, 450)
    # lantern posts on the quay
    for x in (200, 520, 860):
        with prop(x - 8, 380, x + 9, 458, base=457, block=(x - 3, 448, x + 4, 458)):
            with on(GROUND):
                shadow(x, 457, 5, 2)
            R(x - 1, 400, x + 2, 457, DARKWOOD[1]); R(x - 1, 400, x, 457, WOOD[2])
            R(x - 6, 398, x + 7, 401, DARKWOOD[0])
            lantern(x - 4, 401, 0, s=.9)


def boat(x0, x1, y, roof=True):
    cxb = (x0 + x1) // 2
    hw = (x1 - x0) // 2
    for yy in range(-12, 14):
        half = int(hw * (1 - (abs(yy) / 14) ** 2.4) ** .5)
        if yy == 13:
            R(cxb - half, y + yy, cxb + half, y + yy + 2, WATER[0])
        else:
            R(cxb - half, y + yy, cxb + half, y + yy + 1, DARKWOOD[1] if abs(yy) > 9 else WOOD[1])
    for yy in range(-8, 9, 3):
        half = int((hw - 6) * (1 - (abs(yy) / 11) ** 2.4) ** .5)
        R(cxb - half, y + yy, cxb + half, y + yy + 1, WOOD[2]); R(cxb - half, y + yy + 1, cxb + half, y + yy + 2, WOOD[3])
    for yy in range(-12, 13):
        half = int(hw * (1 - (abs(yy) / 14) ** 2.4) ** .5)
        P(cxb - half, y + yy, DARKWOOD[0]); P(cxb + half - 1, y + yy, DARKWOOD[0])
    if roof:
        ROOFB = [(96, 70, 44), (132, 100, 60), (164, 128, 74), (190, 156, 96), (210, 180, 120)]
        ax0, ax1 = cxb - 34, cxb + 34
        for yy in range(-16, 6):
            R(ax0, y + yy, ax1, y + yy + 1, ROOFB[[3, 4, 4, 3, 3, 2, 2, 2, 2, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0][yy + 16]])
        for x in range(ax0, ax1, 3):
            for yy in range(-16, 6):
                if (x // 3 + yy) % 2 == 0:
                    P(x, y + yy, tuple(int(v * .86) for v in get(x, y + yy)))
        R(ax0, y + 6, ax1, y + 8, (40, 28, 26))
        R(ax0 - 1, y - 16, ax0 + 1, y + 6, DARKWOOD[0]); R(ax1 - 1, y - 16, ax1 + 1, y + 6, DARKWOOD[0])
        lantern(x1 - 22, y - 16, 0)
    else:
        R(cxb - 2, y - 40, cxb, y + 2, WOOD[1])  # a mast with a folded sail
        R(cxb - 14, y - 36, cxb + 12, y - 33, (220, 200, 160)); R(cxb - 14, y - 33, cxb + 12, y - 31, (180, 160, 120))
        lantern(cxb + 20, y - 10, 0)
    R(x0 + 6, y - 2, x0 + 16, y + 2, (180, 160, 120))


# ======================= putting it together =======================
def Build():
    LIGHTS.clear(); PROPS.clear(); DOORS.clear(); WALK[:] = False
    street()
    square()
    mine(352, 262)
    tailor(0, 104)
    noodles(110, 262)
    casino(270, 446)
    teahouse(454, 640)
    dumplings(648, 742)
    temple(750, 1024)
    terraces()
    harbour()
    return Package()


def Lit(layer: Layer, night: bool) -> Image.Image:
    A = np.asarray(layer.alb, dtype=np.float32) / 255
    Em = np.asarray(layer.emi, dtype=np.float32) / 255
    rgb, alpha = A[..., :3], A[..., 3:]
    if not night:
        out = rgb * np.array([1.02, 1.0, 0.96], np.float32)
    else:
        yy, xx = np.mgrid[0:layer.h, 0:layer.w].astype(np.float32)
        xx += layer.x0; yy += layer.y0
        L = np.zeros((layer.h, layer.w, 3), np.float32) + np.array([0.30, 0.34, 0.58], np.float32)
        for x, y, r, c, s in LIGHTS:
            if r <= 0 or x + r < layer.x0 or x - r > layer.x0 + layer.w or y - r > layer.y0 + layer.h or y + r < layer.y0:
                continue
            d = np.sqrt((xx - x) ** 2 + ((yy - y) * 1.15) ** 2) / r
            L += (np.clip(1 - d, 0, 1) ** 1.6 * s)[..., None] * (np.array(c, np.float32) / 255)
        bayer = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) + .5) / 16
        B = bayer[(yy % 4).astype(int), (xx % 4).astype(int)][..., None]
        L = np.floor(L / 0.14 + B) * 0.14
        out = rgb * L
        lit = Em.max(axis=2) > 0
        out[lit] = np.maximum(out[lit], Em[lit])
    return Image.fromarray((np.clip(np.concatenate([out, alpha], axis=2), 0, 1) * 255).astype(np.uint8))


def Package():
    """Pictures and the map's data."""
    Sheets = {}
    # pack the props on shelves
    Items = sorted(enumerate(PROPS), key=lambda t: -t[1][0].h)
    SW, x, y, shelf = 1024, 0, 0, 0
    Spots = {}
    for i, (L, _, _) in Items:
        if x + L.w > SW:
            x, y, shelf = 0, y + shelf, 0
        Spots[i] = (x, y)
        x += L.w + 1
        shelf = max(shelf, L.h + 1)
    SH = y + shelf
    for night in (False, True):
        Sheet = Image.new("RGBA", (SW, SH))
        for i, (L, _, _) in enumerate(PROPS):
            Sheet.alpha_composite(Lit(L, night), Spots[i])
        Sheets[f"props_{'night' if night else 'day'}"] = Sheet
        Sheets[f"ground_{'night' if night else 'day'}"] = Lit(GROUND, night)
    Bits = np.packbits(WALK.astype(np.uint8).flatten())
    Data = {
        "size": [W, H], "cell": CELL, "cols": W // CELL, "rows": H // CELL,
        "walk": base64.b64encode(Bits.tobytes()).decode(),
        "props": [{"sx": Spots[i][0], "sy": Spots[i][1], "w": L.w, "h": L.h, "x": L.x0, "y": L.y0, "base": base, "overlay": ov}
                  for i, (L, base, ov) in enumerate(PROPS)],
        "doors": DOORS,
        "spawn": [[512, 270], [470, 276], [556, 276], [430, 266], [600, 266], [512, 284]],
        "fishing": [[322, 604], [716, 584]],
    }
    return Sheets, Data


def Walkable(data: dict, x: float, y: float) -> bool:
    Bits = np.unpackbits(np.frombuffer(base64.b64decode(data["walk"]), np.uint8))
    cx, cy = int(x // data["cell"]), int(y // data["cell"])
    return 0 <= cx < data["cols"] and 0 <= cy < data["rows"] and bool(Bits[cy * data["cols"] + cx])


def Write(out_dir: str = OUT_DIR):
    os.makedirs(out_dir, exist_ok=True)
    Sheets, Data = Build()
    for name, im in Sheets.items():
        im.save(os.path.join(out_dir, f"{name}.png"), optimize=True)
    with open(os.path.join(out_dir, "plaza.json"), "w") as f:
        json.dump(Data, f, separators=(",", ":"))
    return Data


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("The Plaza of the website is made by core/city/plaza_art.py now: give a folder to draw this one into")
    D = Write(sys.argv[1])
    print(f"{len(D['props'])} props, {len(D['doors'])} doors")
