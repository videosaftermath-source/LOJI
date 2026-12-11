"""
The Plaza's loading screens (web/src/pages/plaza/Loading.jsx).

- carga/amasar.png: a cook kneading dough on a floured table, a loop of FRAMES frames of SIZE x SIZE pixels side by
  side, for the screen shown while you go into a place (the Casa de té, the ramen stall, the mine, a minigame). Drawn
  here pixel by pixel in the Plaza's style: a dark outline, shading with a fine dither, light from the top left. The page
  shows it four times its size with no smoothing, so it stays sharp.
- carga/plaza.png: the square at night (its ground and the shops' fronts in one picture), behind the screen shown
  while the Plaza opens.

Run `python -m core.city.loading_art` after changing it; a test checks the pictures are up to date.
"""
import math
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(__file__)
OUT_DIR = os.path.join(HERE, "..", "..", "web", "public", "plaza", "carga")
PLAZA_DIR = os.path.join(HERE, "..", "..", "web", "public", "plaza")
SIZE = 64           # wide
TALL = 72           # high: room for the toque
OY = 8              # everything drawn this much lower
FRAMES = 8

BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - 0.5
LIGHT = np.array([-0.55, -0.62, 0.56])

EDGE = (34, 22, 26)
CLOTH = [(150, 156, 176), (196, 200, 214), (226, 228, 236), (246, 247, 250)]       # the chef's whites
APRON = [(112, 22, 28), (160, 34, 38), (204, 58, 52), (232, 96, 80)]
GOLD = (232, 182, 74)
SKIN = [(176, 104, 78), (214, 146, 112), (240, 186, 150), (252, 214, 184)]
DOUGH = [(196, 160, 112), (226, 196, 148), (244, 224, 186), (254, 244, 220)]
WOOD = [(70, 40, 28), (104, 64, 40), (140, 92, 56), (172, 120, 74)]
HAIR = (58, 36, 32)
CHEEK = (236, 130, 120)
FLOUR = (250, 248, 240)


class Frame:
    def __init__(self):
        self.px = np.zeros((TALL, SIZE, 4), np.uint8)

    def put(self, m, color):
        self.px[m] = (*color, 255)

    def ball(self, cx, cy, rx, ry, pal, edge=EDGE, rot=0.0, flat=0.0, clip=None):
        """A lit, rounded shape: lighter up and left, a fine dither between the tones, a dark outline."""
        y, x = np.mgrid[0:TALL, 0:SIZE]
        dx, dy = x + 0.5 - cx, y + 0.5 - cy - OY
        c, s = math.cos(rot), math.sin(rot)
        u, v = (dx * c + dy * s) / rx, (-dx * s + dy * c) / ry
        m = u * u + v * v <= 1
        if clip is not None:
            m &= clip
        nz = np.sqrt(np.clip(1 - u * u - v * v, 0, 1))
        nx, ny = u * c - v * s, u * s + v * c
        lit = (nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2]) * (1 - flat) + flat * 0.45 + BAYER[y % 4, x % 4] * 0.22
        idx = np.clip(((lit + 0.15) * len(pal)).astype(int), 0, len(pal) - 1)
        for i, col in enumerate(pal):
            self.put(m & (idx == i), col)
        self.outline(m, edge)
        return m

    def outline(self, m, edge=EDGE):
        grown = np.zeros_like(m)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            grown |= np.roll(np.roll(m, dy, 0), dx, 1)
        self.put(grown & ~m, edge)

    def rect(self, x0, y0, x1, y1, color):
        self.px[max(0, y0 + OY):y1 + OY, max(0, x0):x1] = (*color, 255)

    def dot(self, x, y, color):
        if 0 <= x < SIZE and 0 <= y + OY < TALL:
            self.px[y + OY, x] = (*color, 255)

    def limb(self, ax, ay, bx, by, r, pal):
        """A sleeve: a thick, rounded line from the shoulder to the wrist, shaded across."""
        y, x = np.mgrid[0:TALL, 0:SIZE]
        px, py = x + 0.5, y + 0.5 - OY
        vx, vy = bx - ax, by - ay
        L2 = vx * vx + vy * vy
        t = np.clip(((px - ax) * vx + (py - ay) * vy) / L2, 0, 1)
        qx, qy = ax + vx * t - px, ay + vy * t - py
        d = np.sqrt(qx * qx + qy * qy)
        m = d <= r
        # across the sleeve: lit on the side facing up-left
        nlen = math.sqrt(L2)
        side = (qx * (-vy) + qy * vx) / nlen / r  # -1..1
        lit = 0.25 - side * 0.35 * (1 if vx > 0 else -1) + BAYER[y % 4, x % 4] * 0.22 - t * 0.1
        idx = np.clip(((lit + 0.15) * len(pal)).astype(int), 0, len(pal) - 1)
        for i, col in enumerate(pal):
            self.put(m & (idx == i), col)
        self.outline(m)
        return m


def cook(f: int) -> Image.Image:
    """One frame of the loop: press the dough down (it spreads, flour puffs up), roll it back, fold it over."""
    k = f / FRAMES * 2 * math.pi
    press = max(0.0, math.sin(k))               # 0..1, the push down
    bob = round(press * 2)                       # the body goes down with it
    lean = round(math.sin(k) * 1)
    F = Frame()

    hx, hy = 32 + lean, 17 + bob
    wob = math.sin(k - 0.9) * 0.12

    # the body: the chef's whites, the red apron over them
    body = F.ball(32 + lean, 40 + bob, 17, 15, CLOTH)
    y, x = np.mgrid[0:TALL, 0:SIZE]
    y = y - OY
    apron = body & (y >= 33 + bob) & (abs(x + 0.5 - (32 + lean)) <= 12 - (y - 33 - bob) * -0.1)
    F.ball(32 + lean, 44 + bob, 13, 12, APRON, clip=apron, flat=0.25)
    F.rect(32 + lean - 11, 33 + bob, 32 + lean + 12, 34 + bob, GOLD)          # its gold hem
    # the red scarf at the neck
    F.ball(32 + lean, 28 + bob, 7, 3, APRON)

    # the head
    F.ball(hx, hy, 10, 9, SKIN)
    # the toque, over the top of the head: three puffs, then a band wider than the head, sitting on the forehead
    F.ball(hx - 5, hy - 14, 6, 5, CLOTH, rot=wob)
    F.ball(hx + 5, hy - 14, 6, 5, CLOTH, rot=wob)
    F.ball(hx, hy - 16, 7, 6, CLOTH, rot=wob)
    F.rect(hx - 10, hy - 11, hx + 11, hy - 6, CLOTH[2])
    F.rect(hx - 10, hy - 11, hx + 11, hy - 10, CLOTH[3])
    F.rect(hx - 10, hy - 7, hx + 11, hy - 6, CLOTH[1])
    for x in range(hx - 6, hx + 8, 4):
        F.rect(x, hy - 10, x + 1, hy - 7, CLOTH[1])  # its pleats
    F.rect(hx - 11, hy - 12, hx + 12, hy - 11, EDGE)
    F.rect(hx - 11, hy - 6, hx + 12, hy - 5, EDGE)
    F.rect(hx - 11, hy - 12, hx - 10, hy - 5, EDGE)
    F.rect(hx + 11, hy - 12, hx + 12, hy - 5, EDGE)
    # hair under the toque: a fringe and the sides
    for dx in (-8, -7, -4, 0, 1, 4, 7, 8):
        F.dot(hx + dx, hy - 5, HAIR)
    for dx in (-10, -9, 9, 10):
        F.rect(hx + dx, hy - 5, hx + dx + 1, hy + 1, HAIR)
    # the face: happy closed eyes while pushing, open otherwise (and a blink)
    if press > 0.5:
        for ex in (-4, 3):
            F.dot(hx + ex, hy, EDGE); F.dot(hx + ex + 1, hy - 1, EDGE); F.dot(hx + ex + 2, hy, EDGE)
    else:
        for ex in (-4, 3):
            F.rect(hx + ex, hy - 1, hx + ex + 2, hy + 1, EDGE)
            F.dot(hx + ex, hy - 1, (255, 255, 255))
    F.rect(hx - 6, hy + 2, hx - 4, hy + 3, CHEEK)
    F.rect(hx + 5, hy + 2, hx + 7, hy + 3, CHEEK)
    # the mouth: open, puffing, at the bottom of the push
    if press > 0.8:
        F.rect(hx - 1, hy + 4, hx + 3, hy + 7, (120, 40, 44))
        F.rect(hx, hy + 6, hx + 2, hy + 7, (220, 110, 110))
    else:
        F.dot(hx - 2, hy + 4, EDGE); F.rect(hx - 1, hy + 5, hx + 3, hy + 6, EDGE); F.dot(hx + 3, hy + 4, EDGE)

    # the table, floured
    F.rect(5, 50, 59, 53, WOOD[3])
    F.rect(5, 53, 59, 55, WOOD[1])
    F.rect(7, 55, 57, 62, WOOD[2])
    for xx in range(9, 56, 6):
        F.rect(xx, 56, xx + 1, 61, WOOD[1])
    F.rect(9, 61, 12, 64, WOOD[0]); F.rect(52, 61, 55, 64, WOOD[0])
    for xx in range(5, 59):
        F.dot(xx, 49, EDGE); F.dot(xx, 55, EDGE)
    F.rect(4, 49, 5, 62, EDGE); F.rect(59, 49, 60, 62, EDGE); F.rect(6, 62, 58, 63, EDGE)
    for i, (fx, fy) in enumerate(((14, 51), (19, 50), (44, 51), (49, 50), (24, 52), (41, 52), (30, 51))):
        F.dot(fx, fy, FLOUR if i % 2 else (232, 226, 214))

    # the dough: a ball, squashed flat at the bottom of the push, then rolled and folded taller
    fold = max(0.0, -math.sin(k))
    rx, ry = 9 + press * 4 - fold * 1, 6 - press * 2.4 + fold * 1.2
    dx_, dy_ = 32 + lean * 0.5, 49 - ry + 0.5
    F.ball(dx_, dy_, rx, ry, DOUGH, flat=0.1)
    # the fold line while it's folded over
    if fold > 0.4:
        for xx in range(int(dx_ - rx + 3), int(dx_ + rx - 2)):
            F.dot(xx, int(dy_ + 1), DOUGH[0])

    # the arms, from the shoulders down to the hands on the dough
    hand_y = int(dy_ - ry * 0.4) + 1
    for side in (-1, 1):
        sx, sy = 32 + lean + side * 13, 32 + bob
        wx, wy = dx_ + side * (rx - 2), hand_y
        F.limb(sx, sy, wx, wy - 1, 3.6, CLOTH)
        F.ball(wx, wy, 3.2, 2.6, SKIN)

    # flour puffing up at the bottom of the push, drifting off
    puff = math.sin(k - 0.6)
    if puff > 0.3:
        for i, (ox, oy) in enumerate(((-15, -2), (14, -3), (-18, -6), (17, -7), (-11, -8), (12, -10))):
            if i >= int(puff * 6) + 1:
                break
            px_, py_ = int(dx_ + ox * (0.8 + puff * 0.3)), int(49 + oy * puff)
            F.dot(px_, py_, FLOUR)
            if i < 2:
                F.dot(px_ + 1, py_, FLOUR); F.dot(px_, py_ - 1, (236, 232, 222))
    return Image.fromarray(F.px, "RGBA")


def sheet() -> Image.Image:
    out = Image.new("RGBA", (SIZE * FRAMES, TALL), (0, 0, 0, 0))
    for f in range(FRAMES):
        out.paste(cook(f), (f * SIZE, 0))
    return out


def plaza_night() -> Image.Image:
    """The square at night, the ground with the shops' fronts over it: behind the Plaza's loading screen."""
    g = Image.open(os.path.join(PLAZA_DIR, "ground_night.png")).convert("RGBA")
    p = Image.open(os.path.join(PLAZA_DIR, "props_night.png")).convert("RGBA")
    g.alpha_composite(p, (0, 0))
    return g.convert("RGB")


def Write(out_dir: str = OUT_DIR):
    os.makedirs(out_dir, exist_ok=True)
    sheet().save(os.path.join(out_dir, "amasar.png"), optimize=True)
    plaza_night().save(os.path.join(out_dir, "plaza.png"), optimize=True)


if __name__ == "__main__":
    Write()
    print("ok:", OUT_DIR)
