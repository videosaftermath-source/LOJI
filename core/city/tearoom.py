"""
La Casa de té, inside: a room of the Plaza where people walk around together, like the square. Xiao Yue serves teas at
her bar on the left; the lounge on the right is kept for a minigame. Drawn in code with the Plaza's brushes
(core/city/plaza.py), at the same scale, by day and by night.

Run `python -m core.city.tearoom` after changing anything: it writes web/public/plaza/te/
- ground_day.png / ground_night.png, props_day.png / props_night.png, room.json: like the Plaza's (see plaza.py);
- xiaoyue.png: Xiao Yue's mini sheet (core/city/mini.py), drawn by the page behind her bar.

The room, from the back: the wall with the moon window, the back door to the Plaza and the shelves of tea; a raised
wooden floor with a sofa and a low table, and the tea counter; then, down two steps, the floor with a big rug, Xiao
Yue's bar (left) and the lounge (right).
"""

import base64
import json
import os
import random
import sys

import numpy as np
from PIL import Image

from core.city import avatar as AV
from core.city import mini as MN
from core.city import plaza as PZ
from core.city.plaza import (DARKWOOD, GOLD, GREEN, GREY, LANTERN, NAVY, OUT, PAPER, RED, STONE, WOOD, EP, P, R, ellipse,
                             glow, lantern, lattice, light, on, shadow, text)

W, H = 480, 320
CELL = 8
OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "web", "public", "plaza", "te")
rnd = random.Random(11)

WALL = [(92, 30, 36), (128, 44, 46), (160, 62, 56), (190, 88, 72), (214, 120, 96)]
CREAM = [(170, 140, 110), (206, 180, 146), (230, 210, 176), (244, 232, 204)]
TEAK = [(54, 30, 26), (86, 50, 36), (120, 74, 48), (156, 104, 66), (190, 140, 92)]
FLOOR = [(120, 92, 70), (150, 118, 90), (176, 146, 112), (198, 172, 136), (216, 196, 160)]
RUG = [(40, 70, 52), (58, 96, 64), (82, 124, 78), (112, 152, 96)]
SOFA = [(78, 18, 26), (124, 30, 36), (170, 48, 48), (206, 80, 70), (232, 120, 100)]
BAMBOO = [(92, 98, 40), (128, 138, 56), (168, 176, 80), (206, 210, 120)]
CERAMIC = [(160, 170, 176), (206, 214, 216), (238, 242, 240)]

XIAO_YUE = {"body": "b", "skin": "palida", "eyes": "violeta", "hair": "coletas", "hair_color": "negro",
            "top": None, "bottom": None, "shoes": "zapatos-vestir", "outfit": "vestido-imperial", "head": None, "face": None}

STAGE = 196       # the front edge of the raised floor
BAR = (14, 226)   # Xiao Yue's feet (map px), behind her bar
EXIT = (250, 70, 290, 124)  # the back door, to the Plaza


# ======================= what's in the room =======================
WALK = np.zeros((H // CELL, W // CELL), bool)
PROPS = []
DOORS = []


def walk(x0, y0, x1, y1, ok=True):
    for cy in range(H // CELL):
        for cx in range(W // CELL):
            px, py = cx * CELL + CELL / 2, cy * CELL + CELL / 2
            if x0 <= px < x1 and y0 <= py < y1:
                WALK[cy, cx] = ok


class prop:
    """A thing people walk around (its own layer, sorted by its base); `block` can't be walked on."""

    def __init__(self, x0, y0, x1, y1, base=None, block=None, overlay=False):
        self.L = PZ.Layer(x0, y0, x1 - x0, y1 - y0)
        self.base, self.block, self.overlay = (y1 if base is None else base), block, overlay
        self.ctx = on(self.L)

    def __enter__(self):
        return self.ctx.__enter__()

    def __exit__(self, *a):
        self.ctx.__exit__(*a)
        PROPS.append((self.L, self.base, self.overlay))
        if self.block:
            walk(*self.block, ok=False)


GROUND = None


# ---------------- small things ----------------
def cup(x, y, c=CERAMIC):
    R(x, y, x + 3, y + 3, c[1]); R(x, y, x + 3, y + 1, c[2]); P(x + 3, y + 1, c[0])


def teapot(x, y, body=CERAMIC, lid=(70, 110, 120)):
    """A round teapot, its bottom at y."""
    ellipse(x + 5, y - 4, 5, 4, body[1]); ellipse(x + 4, y - 5, 3, 2, body[2])
    R(x + 3, y - 9, x + 7, y - 7, lid); P(x + 4, y - 10, lid)
    R(x - 2, y - 6, x, y - 5, body[0]); P(x - 3, y - 7, body[0])       # spout
    R(x + 10, y - 7, x + 11, y - 3, body[0]); P(x + 9, y - 7, body[0])  # handle


def jar(x, y, c, label=PAPER[1]):
    """A tea caddy, its bottom at y."""
    R(x, y - 10, x + 7, y, c[1]); R(x, y - 10, x + 2, y, c[2]); R(x + 6, y - 10, x + 7, y, c[0])
    R(x - 1, y - 12, x + 8, y - 10, c[0]); R(x + 2, y - 13, x + 5, y - 12, GOLD[2])
    R(x + 2, y - 7, x + 5, y - 3, label); P(x + 3, y - 6, RED[1]); P(x + 3, y - 4, RED[1])


def steam(x, y, n=4):
    for i in range(n):
        yy, xx = y - i * 3, x + (1 if i % 2 else -1)
        for dx, dy in ((0, 0), (1, 0), (0, -1)):
            if rnd.random() < .8:
                c = PZ.get(xx + dx, yy + dy)
                P(xx + dx, yy + dy, tuple(min(255, int(v * .4 + 222 * .6)) for v in c))


def hanging_lamp(cx, top, length):
    R(cx, top, cx + 1, top + length, DARKWOOD[0])
    lantern(cx, top + length, 1, LANTERN, 1.0)


def plant(x, y):
    R(x - 5, y - 8, x + 5, y, CERAMIC[1]); R(x - 5, y - 8, x - 3, y, CERAMIC[2]); R(x - 6, y - 9, x + 6, y - 8, CERAMIC[0])
    R(x - 4, y - 9, x + 4, y - 7, (60, 40, 30))
    for i, (dx, dy, r) in enumerate(((-5, -16, 4), (4, -20, 5), (-2, -26, 5), (5, -31, 4), (-4, -34, 3))):
        ellipse(x + dx, y + dy, r + 1, r, GREEN[1]); ellipse(x + dx - 1, y + dy - 1, r - 1, r - 2, GREEN[2])
        P(x + dx - 2, y + dy - 2, GREEN[3])
    R(x, y - 30, x + 1, y - 9, TEAK[1])


def cushion_sofa(x0, y, w, facing="down"):
    """A red sofa seen from the front, its seat's front at y."""
    R(x0, y - 22, x0 + w, y - 10, SOFA[2]); R(x0, y - 22, x0 + w, y - 20, SOFA[3])   # back
    for bx in range(x0 + w // 6, x0 + w, w // 3):
        for by in (y - 18, y - 14):
            P(bx, by, SOFA[0]); P(bx + 1, by + 1, SOFA[1])
    for k in range(1, 3):
        R(x0 + k * w // 3, y - 22, x0 + k * w // 3 + 1, y - 10, SOFA[1])
    R(x0 - 4, y - 15, x0 + 2, y, SOFA[1]); R(x0 - 4, y - 15, x0 + 2, y - 13, SOFA[3])     # arms
    R(x0 + w - 2, y - 15, x0 + w + 4, y, SOFA[1]); R(x0 + w - 2, y - 15, x0 + w + 4, y - 13, SOFA[3])
    R(x0 + 2, y - 10, x0 + w - 2, y - 2, SOFA[2]); R(x0 + 2, y - 10, x0 + w - 2, y - 8, SOFA[4])  # seat
    for k in range(1, 3):
        R(x0 + k * w // 3, y - 10, x0 + k * w // 3 + 1, y - 2, SOFA[1])
    R(x0 - 4, y - 2, x0 + w + 4, y, SOFA[0])
    for lx in (x0 - 3, x0 + w + 1):
        R(lx, y, lx + 2, y + 2, DARKWOOD[0])


def side_sofa(x, y0, h):
    """A sofa against the right side, facing left: seen from its side, its feet from y0 to y0 + h."""
    R(x + 8, y0 - 14, x + 16, y0 + h, SOFA[2]); R(x + 14, y0 - 14, x + 16, y0 + h, SOFA[1])        # back (right)
    R(x, y0 - 6, x + 10, y0 + h, SOFA[2]); R(x, y0 - 6, x + 10, y0 - 4, SOFA[4])                 # seat
    for k in range(1, 3):
        R(x, y0 - 6 + k * (h + 6) // 3, x + 10, y0 - 5 + k * (h + 6) // 3, SOFA[1])
        P(x + 12, y0 - 10 + k * (h + 6) // 3, SOFA[0])
    R(x - 1, y0 - 12, x + 16, y0 - 6, SOFA[1]); R(x - 1, y0 - 12, x + 16, y0 - 10, SOFA[3])     # arms
    R(x - 1, y0 + h - 4, x + 16, y0 + h + 2, SOFA[1]); R(x - 1, y0 + h - 4, x + 16, y0 + h - 2, SOFA[3])
    R(x - 1, y0 + h + 2, x + 16, y0 + h + 4, SOFA[0])


def armchair(x, y):
    R(x, y - 20, x + 20, y - 8, SOFA[2]); R(x, y - 20, x + 20, y - 18, SOFA[3])
    P(x + 6, y - 15, SOFA[0]); P(x + 13, y - 15, SOFA[0])
    R(x - 3, y - 13, x + 3, y, SOFA[1]); R(x - 3, y - 13, x + 3, y - 11, SOFA[3])
    R(x + 17, y - 13, x + 23, y, SOFA[1]); R(x + 17, y - 13, x + 23, y - 11, SOFA[3])
    R(x + 3, y - 8, x + 17, y - 2, SOFA[2]); R(x + 3, y - 8, x + 17, y - 6, SOFA[4])
    R(x - 3, y - 2, x + 23, y, SOFA[0])


def round_table(cx, y, r=11):
    ellipse(cx, y - 7, r, r // 2 + 1, TEAK[1]); ellipse(cx, y - 8, r, r // 2, TEAK[3]); ellipse(cx - 2, y - 9, r - 4, r // 2 - 2, TEAK[4])
    R(cx - 1, y - 5, cx + 2, y, TEAK[0]); R(cx - 4, y - 1, cx + 5, y, TEAK[0])


def steamer(x, y, n=2):
    """Bamboo steamer baskets (dim sum), stacked; bottom at y."""
    for i in range(n):
        yy = y - i * 4
        ellipse(x + 6, yy - 2, 7, 3, BAMBOO[1]); R(x - 1, yy - 4, x + 13, yy - 1, BAMBOO[1]); R(x - 1, yy - 4, x + 13, yy - 3, BAMBOO[3])
    ellipse(x + 6, y - n * 4 - 1, 7, 3, BAMBOO[2]); ellipse(x + 6, y - n * 4 - 1, 4, 1, BAMBOO[3])


def sack(x, y):
    """A burlap sack of tea leaves, stamped 茶."""
    ellipse(x + 8, y - 8, 9, 8, (150, 120, 80)); ellipse(x + 7, y - 9, 7, 6, (178, 148, 104))
    R(x + 5, y - 18, x + 11, y - 14, (130, 100, 66)); R(x + 6, y - 20, x + 10, y - 18, (178, 148, 104))
    R(x + 5, y - 10, x + 11, y - 5, RED[1]); P(x + 7, y - 9, PAPER[2]); P(x + 8, y - 7, PAPER[2])


# ---------------- the room ----------------
def back_wall():
    with on(GROUND):
        R(0, 0, W, 124, WALL[2])
        # brick-ish texture: a few lighter and darker bricks
        for y in range(4, 92, 6):
            for x in range((y // 6) % 2 * 9, W, 18):
                if rnd.random() < .3:
                    R(x, y, x + 8, y + 3, WALL[3] if rnd.random() < .5 else WALL[1])
        R(0, 0, W, 4, TEAK[0]); R(0, 4, W, 6, GOLD[1])                    # beam at the top
        R(0, 92, W, 124, TEAK[2]); R(0, 92, W, 94, TEAK[4]); R(0, 94, W, 95, GOLD[2])  # wainscot
        for x in range(0, W, 24):
            R(x, 96, x + 1, 124, TEAK[1]); R(x + 1, 96, x + 2, 124, TEAK[3])
        for x in (0, 96, 312, 474):                                       # red lacquer pillars
            R(x, 0, x + 6, 124, RED[1]); R(x + 1, 0, x + 2, 124, RED[3]); R(x + 5, 0, x + 6, 124, RED[0])
            R(x - 1, 6, x + 7, 9, GOLD[2]); R(x - 1, 88, x + 7, 91, GOLD[2])


def moon_window(cx, cy, r):
    """A round window: the tea hills under the moon (night) or the sun (day), with a lattice ring."""
    with on(GROUND):
        ellipse(cx, cy, r + 4, r + 4, TEAK[0]); ellipse(cx, cy, r + 3, r + 3, GOLD[1]); ellipse(cx, cy, r + 1, r + 1, TEAK[1])
        ellipse(cx, cy, r, r, NAVY[1])
        Sky = PZ.Layer(cx - r, cy - r, 2 * r, 2 * r)
        with on(Sky):
            for y in range(cy - r, cy + r):
                t = (y - cy + r) / (2 * r)
                c = tuple(int(a + (b - a) * t) for a, b in zip((58, 70, 130), (196, 130, 120)))
                R(cx - r, y, cx + r, y + 1, c)
            ellipse(cx + r // 3, cy - r // 3, 7, 7, (250, 236, 190)); ellipse(cx + r // 3, cy - r // 3, 7, 7, (255, 240, 200), emi=True)
            for i, (hy, col) in enumerate(((cy + 4, (70, 96, 90)), (cy + 12, (52, 86, 66)), (cy + 20, (40, 72, 52)))):
                for x in range(cx - r, cx + r):
                    yy = hy + int(5 * np.sin((x + i * 17) / (7 + i * 3)))
                    R(x, yy, x + 1, cy + r, col)
                    if (x + i * 3) % 5 == 0:
                        P(x, yy + 2, GREEN[3])
        # the circle mask
        Mask = Image.new("L", (2 * r, 2 * r), 0)
        from PIL import ImageDraw
        ImageDraw.Draw(Mask).ellipse([0, 0, 2 * r - 1, 2 * r - 1], fill=255)
        GROUND.alb.paste(Sky.alb, (cx - r, cy - r), Mask)
        GROUND.emi.paste(Sky.emi, (cx - r, cy - r), Mask)
        for a in range(0, 360, 30):  # lattice spokes at the rim
            x = cx + int((r - 2) * np.cos(np.radians(a))); y = cy + int((r - 2) * np.sin(np.radians(a)))
            P(x, y, TEAK[0]); P(x + 1, y, TEAK[0])
        R(cx - r, cy, cx + r, cy + 1, TEAK[1])
        light(cx, cy + r, 70, (190, 190, 230), .35)


def exit_door():
    x0, y0, x1, y1 = EXIT
    with on(GROUND):
        R(x0 - 4, y0 - 6, x1 + 4, y1, TEAK[0]); R(x0 - 3, y0 - 5, x1 + 3, y0 - 3, GOLD[2])
        lattice(x0, y0, (x0 + x1) // 2 - 1, y1 - 2, TEAK[1])
        lattice((x0 + x1) // 2 + 1, y0, x1, y1 - 2, TEAK[1])
        R((x0 + x1) // 2 - 1, y0, (x0 + x1) // 2 + 1, y1, TEAK[2])
        # noren curtain
        for i, x in enumerate(range(x0, x1, 10)):
            R(x, y0, x + 9, y0 + 16, NAVY[2] if i % 2 else NAVY[1]); R(x, y0, x + 9, y0 + 1, NAVY[2])
        PZ.text((x0 + x1) // 2 - 12, y0 + 2, "出口", PAPER[2], (220, 210, 180))
        R(x0 - 6, y1, x1 + 6, y1 + 4, STONE[2]); R(x0 - 6, y1, x1 + 6, y1 + 1, STONE[4])
        light((x0 + x1) // 2, y0 + 30, 40, (255, 200, 140), .5)
    DOORS.append({"x": x0 - 4, "y": y1 - 8, "w": x1 - x0 + 8, "h": 20, "to": "plaza", "label": "Volver a la Plaza", "icon": "🚪"})


def tea_shelves():
    """The wall behind the tea counter: shelves of tea caddies and a menu board."""
    with on(GROUND):
        sx0, sx1 = 330, 468
        for sy in (40, 62, 84):
            R(sx0, sy, sx1, sy + 3, TEAK[3]); R(sx0, sy + 3, sx1, sy + 4, TEAK[0])
        Colors = [WALL, GREEN, NAVY + [(80, 96, 140)], [(110, 70, 20), (170, 120, 40), (220, 170, 70)], RED, CERAMIC]
        for row, sy in enumerate((40, 62, 84)):
            x = sx0 + 4 + row * 3
            while x < sx1 - 10:
                c = Colors[rnd.randrange(len(Colors))]
                if rnd.random() < .7:
                    jar(x, sy, c)
                else:
                    cup(x, sy - 3); cup(x + 4, sy - 3, CERAMIC)
                x += 12
        # the menu board 茶单
        mx, my = 336, 6
        R(mx - 1, my - 1, mx + 41, my + 21, TEAK[0]); R(mx, my, mx + 40, my + 20, (30, 44, 38))
        PZ.text(mx + 8, my + 4, "茶单", (236, 224, 190), (180, 170, 140))


def stage():
    """The raised wooden floor at the back, and the two steps down."""
    with on(GROUND):
        PZ.planks_h(0, 124, W, STAGE, TEAK, h=5)
        for k, y in enumerate((STAGE, STAGE + 4)):
            R(0, y, W, y + 4, TEAK[1 - k + 1]); R(0, y, W, y + 1, TEAK[4]); R(0, y + 3, W, y + 4, TEAK[0])
        R(0, STAGE + 8, W, STAGE + 10, (30, 20, 20))
        # the lower floor: pale wood
        PZ.planks_h(0, STAGE + 10, W, H, FLOOR, h=6)
        # rugs
        ellipse(155, 160, 42, 16, RUG[0]); ellipse(155, 159, 40, 14, RUG[1]); ellipse(150, 157, 28, 8, RUG[2])
        R(168, 236, 332, H - 6, RUG[0]); R(170, 238, 330, H - 8, RUG[1])
        for k in range(5):  # the rug's soft waves
            for x in range(172, 328):
                y = 250 + k * 13 + int(3 * np.sin((x + k * 11) / 9))
                if y < H - 9:
                    P(x, y, RUG[2])
        R(170, 238, 330, 240, RUG[3])


def railing(x0, x1, y):
    with prop(x0, y - 14, x1, y + 2, base=y, block=(x0, y - 10, x1, y + 4)):
        R(x0, y - 12, x1, y - 10, GOLD[2]); R(x0, y - 12, x1, y - 11, GOLD[3])
        for x in range(x0 + 2, x1, 14):
            R(x, y - 10, x + 2, y, GOLD[1]); R(x - 1, y - 1, x + 3, y + 1, GOLD[0])


def tea_counter():
    """The counter on the raised floor, on the right: cups, a brass urn steaming, the till."""
    x0, x1, y = 330, 452, 168
    with prop(x0 - 4, y - 46, x1 + 4, y + 4, base=y, block=(x0 - 2, y - 26, x1 + 2, y + 4)):
        R(x0, y - 22, x1, y, TEAK[2]); R(x0, y - 22, x1, y - 19, TEAK[4]); R(x0, y - 2, x1, y, TEAK[0])
        for x in range(x0 + 10, x1, 20):
            R(x, y - 18, x + 1, y - 2, TEAK[1])
            R(x + 4, y - 14, x + 12, y - 6, RED[1]); R(x + 5, y - 13, x + 11, y - 7, RED[2])
        R(x0 - 2, y - 25, x1 + 2, y - 22, CERAMIC[1]); R(x0 - 2, y - 25, x1 + 2, y - 24, CERAMIC[2])
        for i, x in enumerate(range(x0 + 4, x0 + 40, 7)):
            cup(x, y - 29)
        teapot(x0 + 46, y - 25, lid=(140, 60, 50))
        # brass urn: a round belly on a foot, a lid with a knob, a tap
        ux = x1 - 34
        R(ux + 3, y - 29, ux + 11, y - 25, GOLD[0])
        ellipse(ux + 7, y - 36, 8, 8, GOLD[1]); ellipse(ux + 5, y - 38, 5, 5, GOLD[2]); ellipse(ux + 4, y - 40, 2, 2, GOLD[3])
        R(ux + 1, y - 46, ux + 13, y - 43, GOLD[1]); R(ux + 1, y - 46, ux + 13, y - 45, GOLD[3]); R(ux + 6, y - 49, ux + 8, y - 46, GOLD[3])
        R(ux + 14, y - 34, ux + 18, y - 32, GOLD[1])
        glow(ux + 5, y - 30, ux + 9, y - 27, (255, 150, 60), (255, 170, 80))
        steam(ux + 7, y - 50, 4)
        # the till: a little abacus
        ax = x1 - 14
        R(ax, y - 32, ax + 12, y - 25, TEAK[1]); R(ax + 1, y - 31, ax + 11, y - 26, TEAK[3])
        for r_ in range(3):
            for b in range(4):
                P(ax + 2 + b * 3, y - 30 + r_ * 2, RED[2] if b % 2 else GOLD[2])
        light(ux + 7, y - 30, 40, (255, 170, 90), .6)


def lounge():
    """The sofa and the low table on the raised floor, under the window."""
    with prop(104, 98, 210, 128, base=126, block=(100, 106, 212, 130)):
        cushion_sofa(110, 126, 90)
    with prop(130, 140, 182, 160, base=158, block=(132, 146, 180, 160)):
        R(134, 146, 178, 152, TEAK[3]); R(134, 146, 178, 147, TEAK[4]); R(134, 152, 178, 154, TEAK[0])
        for lx in (136, 174):
            R(lx, 154, lx + 2, 158, TEAK[0])
        teapot(146, 147, lid=(70, 120, 90)); cup(160, 143); cup(166, 144)
        R(168, 147, 176, 151, PAPER[2]); R(169, 148, 175, 149, (120, 120, 120))
    with prop(212, 118, 246, 168, base=166, block=(218, 152, 242, 168)):
        plant(230, 166)
    for cx in (130, 180):
        with prop(cx - 6, 0, cx + 7, 30, overlay=True):
            hanging_lamp(cx, 0, 16)


def xiaoyue_bar():
    """Xiao Yue's bar, front left: a bamboo-framed stall with jars, steamers and a kettle on the stove.
    She stands behind it (the page draws her, at BAR)."""
    x0, x1, y = 4, 118, 252
    # the back of her corner: a bamboo frame with a sign on top, and a shelf of tea
    with prop(x0, 144, x1 + 6, 214, base=200, block=(x0, 196, x1 + 4, 206)):
        for x in (x0 + 2, x1):
            R(x, 164, x + 4, 212, BAMBOO[1]); R(x, 164, x + 1, 212, BAMBOO[3])
            for yy in range(170, 212, 9):
                R(x - 1, yy, x + 5, yy + 1, BAMBOO[0])
        R(x0, 164, x1 + 6, 168, BAMBOO[2]); R(x0, 164, x1 + 6, 165, BAMBOO[3]); R(x0, 167, x1 + 6, 168, BAMBOO[0])
        sx = (x0 + x1) // 2 - 30
        R(sx - 1, 145, sx + 63, 164, TEAK[0]); R(sx, 146, sx + 62, 163, RED[1]); R(sx + 1, 147, sx + 61, 148, RED[3])
        PZ.text(sx + 7, 148, "小月茶铺", GOLD[3], (255, 220, 140))
        for x in (sx + 8, sx + 54):
            R(x, 163, x + 1, 165, DARKWOOD[0])
        for k, yy in enumerate((182, 198)):  # shelves of tea behind her
            R(x0 + 8, yy, x1 - 4, yy + 2, TEAK[3]); R(x0 + 8, yy + 2, x1 - 4, yy + 3, TEAK[0])
            for i, x in enumerate(range(x0 + 10 + k * 5, x1 - 12, 12)):
                if (i + k) % 3 == 2:
                    cup(x, yy - 3); cup(x + 4, yy - 3)
                else:
                    jar(x, yy, [WALL, GREEN, NAVY + [(80, 96, 140)], RED][(i + k) % 4])
        light((x0 + x1) // 2, 156, 40, (255, 190, 110), .6)
    # the counter in front of her
    with prop(x0, y - 30, x1 + 6, y + 4, base=y, block=(x0, y - 20, x1 + 6, y + 4)):
        R(x0, y - 18, x1, y, BAMBOO[1])
        for x in range(x0, x1, 5):
            R(x, y - 18, x + 1, y, BAMBOO[0]); R(x + 1, y - 18, x + 2, y, BAMBOO[3])
        R(x0 - 2, y - 22, x1 + 4, y - 18, TEAK[3]); R(x0 - 2, y - 22, x1 + 4, y - 21, TEAK[4]); R(x0 - 2, y - 18, x1 + 4, y - 17, TEAK[0])
        R(x0, y - 2, x1, y, BAMBOO[0])
        # on the counter: steamers, cups, a teapot and a little stove with the kettle
        steamer(x0 + 6, y - 22, 3)
        cup(x0 + 26, y - 25); cup(x0 + 31, y - 25); cup(x0 + 36, y - 25)
        teapot(x0 + 48, y - 22, body=[(90, 50, 40), (130, 76, 56), (170, 110, 80)], lid=(90, 50, 40))
        sx = x1 - 30
        R(sx, y - 28, sx + 16, y - 22, GREY[1]); R(sx, y - 28, sx + 16, y - 27, GREY[3])
        glow(sx + 4, y - 26, sx + 12, y - 23, (255, 120, 40), (255, 150, 60))
        ellipse(sx + 8, y - 31, 7, 4, GREY[2]); ellipse(sx + 7, y - 32, 5, 2, GREY[4])
        R(sx + 14, y - 33, sx + 17, y - 31, GREY[2])
        steam(sx + 8, y - 36, 5)
        # a sign hanging at the front: 茶
        R(x1 - 6, y - 16, x1 + 4, y - 4, RED[1]); R(x1 - 5, y - 15, x1 + 3, y - 5, RED[2])
        PZ.text(x1 - 6, y - 17, "茶", GOLD[3], (255, 220, 140))
        light(sx + 8, y - 24, 50, (255, 150, 70), .8)
        light(60, 230, 70, (255, 190, 120), .5)
    # a basket of fruit and steamers on the floor by the bar
    with prop(x0, y + 4, x0 + 34, y + 30, base=y + 28, block=(x0, y + 12, x0 + 34, y + 30)):
        steamer(x0 + 2, y + 28, 2); steamer(x0 + 18, y + 28, 1)
    DOORS.append({"x": x0 + 20, "y": y, "w": x1 - x0 - 20, "h": 22, "to": "npc:xiaoyue", "label": "Xiao Yue · Té", "icon": "🍵"})


def front_lounge():
    """The big rug in the middle, an armchair and a round table; the corner on the right with its sofa."""
    with prop(196, 254, 224, 280, base=278, block=(194, 262, 226, 280)):
        armchair(200, 278)
    with prop(240, 256, 280, 282, base=280, block=(242, 270, 278, 282)):
        round_table(260, 280, 13)
        steamer(253, 270, 1); cup(266, 269)
    for x, y in ((150, 262), (150, 290)):
        with prop(x - 9, y - 10, x + 10, y + 2, base=y, block=(x - 8, y - 6, x + 9, y + 2)):
            ellipse(x, y - 5, 9, 4, TEAK[1]); ellipse(x, y - 6, 9, 3, (220, 170, 70)); ellipse(x, y - 6, 6, 2, (240, 200, 110))
            for a in range(0, 360, 60):
                P(x + int(5 * np.cos(np.radians(a))), y - 6 + int(2 * np.sin(np.radians(a))), (200, 140, 50))
            R(x - 1, y - 3, x + 2, y, TEAK[0])
    # the right corner: Atrapabolsas, the minigame. A sofa, a low table, sacks of tea and a sign with the game on it
    with prop(370, 202, 462, 236, base=234, block=(366, 214, 466, 236)):
        cushion_sofa(376, 234, 80)
    with prop(394, 250, 444, 276, base=274, block=(392, 262, 446, 276)):
        R(398, 258, 440, 264, TEAK[3]); R(398, 258, 440, 259, TEAK[4]); R(398, 264, 440, 266, TEAK[0])
        for lx in (400, 436):
            R(lx, 266, lx + 2, 272, TEAK[0])
        teapot(406, 259, lid=(140, 60, 50)); cup(420, 255); cup(428, 256)
    with prop(440, 290, 478, 318, base=316, block=(440, 296, 480, 320)):
        sack(442, 316); sack(458, 314)
    with prop(462, 196, 480, 246, base=244, block=(462, 226, 480, 246)):
        plant(471, 244)
    with prop(344, 222, 366, 262, base=260, block=(346, 252, 364, 262)):
        game_sign(355, 260)
    DOORS.append({"x": 340, "y": 236, "w": 120, "h": 24, "to": "/plaza/sacos", "label": "Atrapabolsas", "icon": "🎒"})


def game_sign(cx, y):
    """A standing board for Atrapabolsas: a sack of tea falling into open hands, on paper, under a red top."""
    R(cx - 1, y - 12, cx + 1, y, TEAK[0]); R(cx - 6, y - 2, cx + 6, y, TEAK[1])                 # post and foot
    R(cx - 10, y - 36, cx + 10, y - 12, TEAK[1]); R(cx - 9, y - 35, cx + 9, y - 13, PAPER[2])  # the board
    R(cx - 10, y - 38, cx + 10, y - 35, RED[1]); R(cx - 10, y - 38, cx + 10, y - 37, RED[2])
    sack(cx - 8, y - 20)
    for dx in (-6, 5):                                                                            # the hands
        R(cx + dx, y - 17, cx + dx + 3, y - 15, (230, 190, 160)); P(cx + dx + (0 if dx < 0 else 2), y - 18, (230, 190, 160))


def Build():
    global GROUND
    PZ.LIGHTS.clear(); PROPS.clear(); DOORS.clear(); WALK[:] = False
    GROUND = PZ.Layer(0, 0, W, H, opaque=True)
    PZ.CUR = GROUND
    rnd.seed(11); PZ.rnd.seed(11)
    back_wall()
    moon_window(155, 48, 36)
    exit_door()
    tea_shelves()
    stage()
    walk(4, 128, W - 4, STAGE + 6)        # the raised floor
    walk(4, STAGE + 6, W - 4, H - 6)       # the lower floor
    walk(0, 0, W, 128, False)
    walk(0, STAGE, 124, 256, False)        # behind Xiao Yue's bar: her side
    railing(4, 96, STAGE + 2)
    railing(330, 470, STAGE + 2)
    lounge()
    tea_counter()
    xiaoyue_bar()
    front_lounge()
    hanging = [(60, 12), (420, 12)]
    for cx, top in hanging:
        with prop(cx - 6, 0, cx + 7, 30, overlay=True):
            hanging_lamp(cx, 0, top)
    return Package()


def Package():
    Sheets = {}
    Items = sorted(enumerate(PROPS), key=lambda t: -t[1][0].h)
    SW, x, y, shelf = 512, 0, 0, 0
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
        "spawn": [[262, 140], [276, 146], [248, 146], [270, 156]],
        "fishing": [],
        "npcs": [{"id": "xiaoyue", "name": "Xiao Yue", "x": 60, "y": 222, "sheet": "/plaza/te/xiaoyue.png"}],
    }
    return Sheets, Data


def Lit(layer, night):
    """Inside, the day is the window's light and the night the lamps': a softer night than the Plaza's."""
    if not night:
        return PZ.Lit(layer, False)
    Img = PZ.Lit(layer, True)
    A = np.asarray(Img, dtype=np.float32)
    Base = np.asarray(PZ.Lit(layer, False), dtype=np.float32)
    Out = A * .65 + Base * .35 * np.array([.8, .72, .7, 1], np.float32)
    Out[..., 3] = A[..., 3]
    return Image.fromarray(np.clip(Out, 0, 255).astype(np.uint8))


def XiaoYue() -> Image.Image:
    """Her mini sheet, with the flower in her hair."""
    Sheet = MN.Sheet(XIAO_YUE)
    for c in range(len(MN.FRAMES)):
        x, y = c * MN.W, 0
        for dx, dy, col in ((11, 3, (255, 190, 210)), (12, 3, (255, 236, 240)), (11, 4, (240, 140, 170)), (12, 2, (255, 190, 210))):
            Sheet.putpixel((x + dx, y + dy), (*col, 255))
    return Sheet


def Write(out_dir: str = OUT_DIR):
    os.makedirs(out_dir, exist_ok=True)
    Sheets, Data = Build()
    for name, im in Sheets.items():
        im.save(os.path.join(out_dir, f"{name}.png"), optimize=True)
    XiaoYue().save(os.path.join(out_dir, "xiaoyue.png"), optimize=True)
    with open(os.path.join(out_dir, "room.json"), "w") as f:
        json.dump(Data, f, separators=(",", ":"))
    return Data


if __name__ == "__main__":
    D = Write(sys.argv[1] if len(sys.argv) > 1 else OUT_DIR)
    print(f"{len(D['props'])} props, {len(D['doors'])} doors")
