"""
Atrapabolsas' art (the minigame in the Casa de té).

- sacos_bg.png (1280x800): the tea house's back yard at dusk, from the picture the owner chose
  (core/city/assets/sacos/patio.webp). Its HUD text and the sack flying over the roof are painted out here, so the page
  can draw its own. The game plays on a 320x200 grid over it (one pixel of the grid is 4 of the picture).
- sacos_sprites.png: one 40x40 cell per thing (see SPRITES), drawn here in the same style: a dark outline, burlap
  shaded with a fine dither, the red tea seal. A sack (and the same sack turning), a sack lying flat (carried on the
  head, or put on the shelf), the three things to dodge and the peach that gives a life back.

Run `python -m core.city.sacks_art` after changing it; a test checks the pictures are up to date.
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(__file__)
OUT_DIR = os.path.join(HERE, "..", "..", "web", "public", "plaza")
SOURCE = os.path.join(HERE, "assets", "sacos", "patio.webp")
CELL = 40
SPRITES = ["sack", "sack_turn", "sack_flat", "tetera", "jarron", "maceta", "melocoton"]

BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - 0.5
LIGHT = np.array([-0.55, -0.65, 0.52])

BURLAP = [(110, 76, 46), (152, 114, 72), (190, 154, 104), (216, 186, 134), (236, 216, 172)]
BURLAP_EDGE = (74, 48, 30)
PAPER = [(214, 198, 170), (240, 230, 208)]
SEAL = (168, 38, 34)
IRON = [(28, 30, 38), (48, 52, 62), (76, 82, 94), (112, 120, 134), (160, 168, 180)]
IRON_EDGE = (14, 14, 20)
PORCELAIN = [(150, 160, 178), (196, 204, 218), (228, 232, 240), (248, 250, 252)]
BLUE = [(28, 46, 120), (52, 84, 170)]
CERAMIC = [(24, 70, 82), (38, 102, 112), (62, 140, 146), (110, 186, 184)]
LEAF = [(26, 58, 34), (40, 88, 46), (64, 124, 62), (104, 160, 82), (150, 196, 110)]
BARK = [(50, 30, 22), (86, 56, 36), (120, 82, 52)]
PEACH = [(176, 70, 76), (220, 112, 112), (242, 156, 140), (250, 196, 170), (255, 230, 210)]


# ======================= the yard =======================
def background() -> Image.Image:
    """The owner's picture, without its HUD text and the sack in the air (they're drawn by the page)."""
    src = np.asarray(Image.open(SOURCE).convert("RGB")).astype(float)
    out = src.copy()
    rnd = random.Random(3)
    # the HUD text on the sky: each row again, from its two ends (the sky changes slowly)
    y0, y1, x0, x1 = 4, 60, 6, 776
    for y in range(y0, y1):
        a, b = src[y, x0 - 4:x0].mean(0), src[y, x1:x1 + 4].mean(0)
        k = (np.arange(x0, x1) - x0)[:, None] / (x1 - x0)
        out[y, x0:x1] = a * (1 - k) + b * k + np.array([rnd.uniform(-2, 2) for _ in range(x1 - x0)])[:, None]
    # ...blended into the old sky below it, on the left where it's open
    for y in range(y1, y1 + 14):
        k = (y - y1 + 1) / 15
        a, b = src[y, x0 - 4:x0].mean(0), src[y, 350:354].mean(0)
        t = (np.arange(x0, 350) - x0)[:, None] / (350 - x0)
        out[y, x0:350] = (a * (1 - t) + b * t) * (1 - k) + src[y, x0:350] * k
    for _ in range(9):  # a few stars back
        x, y = rnd.randrange(x0, x1 - 8), rnd.randrange(y0, y1 - 8)
        out[y:y + 4, x:x + 4] = (230, 220, 240)
    # the sack over the roofs: the pagoda is symmetric, mirror its left side; the low roof goes on to meet it
    cx = 557
    for x in range(636, 840):
        out[80:150, x] = src[80:150, 2 * cx - x]
    for x in range(752, 840):
        out[80:150, x] = src[80:150, 852]
    # the roof tiles under it: the same rows further left (they repeat)
    out[150:212, 636:840] = src[150:212, 436:640]
    return Image.fromarray(out.clip(0, 255).astype(np.uint8))


# ======================= the sprites =======================
class Sheet:
    def __init__(self):
        self.a = np.zeros((CELL, CELL * len(SPRITES), 4), np.uint8)

    def put(self, x, y, c):
        if 0 <= y < self.a.shape[0] and 0 <= x < self.a.shape[1]:
            self.a[y, x] = (*c[:3], 255)


S = None


def mask_of(draw_fn, w=CELL, h=CELL):
    m = Image.new("L", (w, h), 0)
    draw_fn(ImageDraw.Draw(m))
    return np.asarray(m) > 0


def ellipse_mask(cx, cy, rx, ry, rot=0.0):
    y, x = np.mgrid[0:CELL, 0:CELL]
    dx, dy = x + 0.5 - cx, y + 0.5 - cy
    c, s = math.cos(rot), math.sin(rot)
    u, v = dx * c + dy * s, -dx * s + dy * c
    return (u / rx) ** 2 + (v / ry) ** 2 <= 1


def shade(ox, m, pal, cx, cy, rx, ry, edge, rot=0.0, flat=0.0, grain=0.0, seed=1):
    """Fill a shape like a lit, rounded thing: lighter up and left, a fine dither between the tones, a dark outline."""
    rnd = np.random.default_rng(seed)
    y, x = np.mgrid[0:CELL, 0:CELL]
    dx, dy = x + 0.5 - cx, y + 0.5 - cy
    c, s = math.cos(rot), math.sin(rot)
    u, v = (dx * c + dy * s) / rx, (-dx * s + dy * c) / ry
    nz = np.sqrt(np.clip(1 - u * u - v * v, 0, 1))
    nx, ny = u * c - v * s, u * s + v * c
    lit = (nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2]) * (1 - flat) + flat * 0.45
    lit = lit + BAYER[y % 4, x % 4] * 0.22 + (rnd.random((CELL, CELL)) - 0.5) * grain
    idx = np.clip(((lit + 0.15) / 1.0 * len(pal)).astype(int), 0, len(pal) - 1)
    for yy, xx in zip(*np.nonzero(m)):
        S.put(ox + xx, yy, pal[idx[yy, xx]])
    outline(ox, m, edge)


def outline(ox, m, edge):
    grown = np.zeros_like(m)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        grown |= np.roll(np.roll(m, dy, 0), dx, 1)
    for yy, xx in zip(*np.nonzero(grown & ~m)):
        S.put(ox + xx, yy, edge)


def seal(ox, x, y, big=True):
    """The tea stamp: a paper label with a red square seal (a maze of lines, like a carved chop)."""
    w = 8 if big else 6
    for yy in range(y, y + w):
        for xx in range(x, x + w):
            S.put(ox + xx, yy, PAPER[1] if (yy - y) > 0 else PAPER[0])
    for yy in range(y + 1, y + w - 1):
        for xx in range(x + 1, x + w - 1):
            on = yy in (y + 1, y + w - 2) or xx in (x + 1, x + w - 2)
            if big:
                on = on or (yy == y + 3 and xx < x + 5) or (yy == y + 4 and xx > x + 2) or (xx == x + 4 and yy == y + 2)
            if on:
                S.put(ox + xx, yy, SEAL)
    for xx in range(x, x + w):
        S.put(ox + xx, y + w, BURLAP[1])


def stitches(ox, pts, c=BURLAP[0]):
    for i, (x, y) in enumerate(pts):
        if i % 2 == 0:
            S.put(ox + x, y, c)


def sack(ox):
    """Upright, tied at the neck: a plump burlap sack, 26 wide."""
    body = ellipse_mask(20, 25, 12.5, 10.5) | ellipse_mask(20, 20, 10, 8)
    neck = mask_of(lambda d: d.polygon([(16, 8), (24, 8), (27, 15), (13, 15)], fill=1))
    tuft = mask_of(lambda d: d.polygon([(15, 4), (19, 6), (21, 3), (23, 6), (26, 4), (24, 9), (16, 9)], fill=1))
    shade(ox, body | neck, BURLAP, 18, 22, 14, 14, BURLAP_EDGE, grain=0.12, seed=2)
    shade(ox, tuft, BURLAP, 20, 5, 6, 4, BURLAP_EDGE, grain=0.1, seed=3)
    for x in range(14, 27):  # the rope
        S.put(ox + x, 10, BURLAP[0]); S.put(ox + x, 11, (120, 40, 34) if x % 3 else (90, 28, 24))
    stitches(ox, [(x, 33) for x in range(11, 30)])
    seal(ox, 16, 21)


def sack_turn(ox):
    """Turning in the air: long and tilted, like a pillow thrown."""
    rot = -0.55
    m = ellipse_mask(20, 21, 15, 8.5, rot)
    shade(ox, m, BURLAP, 20, 21, 15, 8.5, BURLAP_EDGE, rot=rot, grain=0.12, seed=4)
    # the tied end, up and right, and a seam along it
    ear = mask_of(lambda d: d.polygon([(30, 7), (34, 4), (35, 9), (32, 12)], fill=1))
    shade(ox, ear & ~m, BURLAP, 33, 8, 3, 3, BURLAP_EDGE, grain=0.1, seed=5)
    for t in range(-12, 13):
        x, y = 20 + t * math.cos(rot), 21 + t * math.sin(rot) + 3
        if t % 2 == 0:
            S.put(ox + int(round(x)), int(round(y)), BURLAP[0])
    seal(ox, 16, 17, big=False)


def sack_flat(ox):
    """Lying down, 36 wide and 11 high: carried on the head, or stacked on the shelf."""
    m = ellipse_mask(20, 31, 17.5, 6) | mask_of(lambda d: d.rectangle([4, 30, 35, 35], fill=1))
    m &= ellipse_mask(20, 32, 18.5, 8)
    shade(ox, m, BURLAP, 18, 29, 19, 8, BURLAP_EDGE, flat=0.2, grain=0.12, seed=6)
    for x in range(5, 36):  # the seam round its middle, and its shadowed belly
        if x % 2 == 0:
            S.put(ox + x, 33, BURLAP[1])
    for x in range(7, 34):
        S.put(ox + x, 36, BURLAP[0])
    seal(ox, 17, 28, big=False)


def tetera(ox):
    """A cast-iron teapot, heavy and dark, studded."""
    body = ellipse_mask(20, 25, 11, 9.5)
    spout = mask_of(lambda d: d.polygon([(10, 24), (3, 15), (6, 14), (12, 21)], fill=1))
    lid = ellipse_mask(20, 15, 6, 2.5) | mask_of(lambda d: d.rectangle([18, 10, 21, 14], fill=1))
    shade(ox, body, IRON, 18, 22, 12, 11, IRON_EDGE, grain=0.05, seed=7)
    shade(ox, spout & ~body, IRON, 6, 16, 6, 6, IRON_EDGE, seed=8)
    shade(ox, lid, IRON, 19, 13, 6, 4, IRON_EDGE, seed=9)
    for yy in range(19, 33, 3):  # the studs
        for xx in range(11 + (yy % 2), 30, 3):
            if body[yy, xx] and not body[yy - 2, xx] is False:
                S.put(ox + xx, yy, IRON[0])
                S.put(ox + xx, yy - 1, IRON[3])
    for a in range(200, 341, 4):  # the arched handle
        r = math.radians(a)
        x, y = 20 + 10 * math.cos(r), 18 + 8 * math.sin(r)
        S.put(ox + int(round(x)), int(round(y)), IRON[1]); S.put(ox + int(round(x)), int(round(y)) - 1, IRON_EDGE)


def jarron(ox):
    """A tall porcelain vase, blue on white."""
    body = ellipse_mask(20, 25, 10, 10) | mask_of(lambda d: d.polygon([(15, 8), (25, 8), (27, 18), (13, 18)], fill=1))
    body &= ~mask_of(lambda d: d.rectangle([0, 36, 39, 39], fill=1))
    rim = mask_of(lambda d: d.rectangle([13, 5, 26, 8], fill=1))
    shade(ox, body, PORCELAIN, 17, 22, 12, 14, (60, 66, 84), grain=0.04, seed=10)
    shade(ox, rim, PORCELAIN, 18, 5, 8, 3, (60, 66, 84), seed=11)
    for x in range(12, 29):  # two blue bands and a cloud scroll between them
        for y in (14, 31):
            if body[y, x]:
                S.put(ox + x, y, BLUE[0])
    for a in range(0, 360, 20):
        r = math.radians(a)
        x, y = 20 + 6 * math.cos(r), 23 + 4 * math.sin(r)
        S.put(ox + int(round(x)), int(round(y)), BLUE[1])
    for x, y in ((18, 22), (21, 24), (19, 25), (22, 22)):
        S.put(ox + x, y, BLUE[1])


def maceta(ox):
    """A bonsai in a glazed pot."""
    pot = mask_of(lambda d: d.polygon([(7, 26), (33, 26), (30, 35), (10, 35)], fill=1))
    shade(ox, pot, CERAMIC, 16, 26, 16, 10, (14, 34, 40), flat=0.3, seed=12)
    for x in range(8, 33):
        S.put(ox + x, 27, CERAMIC[3])
    for (x0, y0), (x1, y1) in (((20, 26), (17, 19)), ((17, 19), (22, 13)), ((22, 13), (27, 10))):  # the trunk
        for t in range(0, 11):
            x, y = x0 + (x1 - x0) * t / 10, y0 + (y1 - y0) * t / 10
            for k in (0, 1):
                S.put(ox + int(round(x)) + k, int(round(y)), BARK[1 + k])
    for i, (cx, cy, rx, ry) in enumerate(((12, 15, 7, 4), (28, 9, 7, 4), (21, 6, 6, 3.5), (30, 18, 5, 3))):
        shade(ox, ellipse_mask(cx, cy, rx, ry), LEAF, cx - 1, cy - 1, rx + 1, ry + 1, LEAF[0], grain=0.25, seed=13 + i)


def melocoton(ox):
    """A peach of long life: a life back."""
    body = ellipse_mask(20, 23, 11, 10.5) | ellipse_mask(20, 16, 6, 5)
    shade(ox, body, PEACH, 16, 19, 13, 13, (110, 40, 48), grain=0.05, seed=17)
    for t in range(-9, 11):  # the crease
        S.put(ox + 21 + int(round(math.sin(t / 6) * 1.5)), 22 + t, PEACH[0] if t < 6 else PEACH[1])
    shade(ox, ellipse_mask(27, 10, 6, 3, 0.4), LEAF, 26, 9, 6, 4, LEAF[0], rot=0.4, seed=18)
    shade(ox, ellipse_mask(14, 10, 5, 2.5, -0.5), LEAF, 13, 9, 5, 3, LEAF[0], rot=-0.5, seed=19)
    for y in range(8, 13):
        S.put(ox + 20, y, BARK[1])


def sprites() -> Image.Image:
    global S
    S = Sheet()
    for i, name in enumerate(SPRITES):
        globals()[name](i * CELL)
    return Image.fromarray(S.a, "RGBA")


def Write(out_dir: str = OUT_DIR):
    os.makedirs(out_dir, exist_ok=True)
    background().save(os.path.join(out_dir, "sacos_bg.png"), optimize=True)
    sprites().save(os.path.join(out_dir, "sacos_sprites.png"), optimize=True)


if __name__ == "__main__":
    Write()
