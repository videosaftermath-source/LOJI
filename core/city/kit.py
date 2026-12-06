"""
LOJI's building kit: original Beijing-style buildings made of voxels (10 voxels = 1 map unit).
Each function returns a Model whose ground covers [0, F) x [0, F) at z = 0, F being the plot's size in voxels.
"""

import math
import random

from core.city.voxel import Model, mul

BRICK, BRICK2 = (150, 150, 156), (132, 132, 140)
TILE, TILE2, RIDGE = (84, 92, 108), (66, 72, 88), (40, 44, 56)
RED, RED2 = (170, 38, 40), (140, 30, 34)
GOLD, GOLD2 = (232, 182, 66), (200, 152, 52)
WOOD, PAPER, LIT = (120, 78, 48), (236, 214, 160), (255, 206, 110)
STONE, STONE2 = (176, 168, 152), (160, 152, 138)
MARBLE, MARBLE2 = (232, 228, 220), (214, 210, 202)
LEAF, LEAF2, LEAF3, TRUNK = (78, 128, 62), (98, 150, 70), (64, 108, 52), (96, 66, 44)
PINK = (236, 150, 176)
WATER, WATER2 = (52, 120, 184), (72, 142, 200)
GRASS, GRASS2 = (96, 140, 74), (86, 128, 66)
LANTERN = (255, 70, 50)
TEAL = (60, 110, 120)


def brick(x, y, z):
    return BRICK if (x + y + z * 2) % 3 else BRICK2


def paving(x, y, z):
    return STONE if (x // 2 + y // 2) % 2 else STONE2


def grass(x, y, z):
    return GRASS if (x * 7 + y * 3) % 5 else GRASS2


def tree(m, cx, cy, z0, h=5, r=3, rnd=None, blossom=False):
    rnd = rnd or random.Random(cx * 31 + cy)
    for z in range(z0, z0 + h):
        m.put(cx, cy, z, TRUNK)
    for x in range(cx - r, cx + r + 1):
        for y in range(cy - r, cy + r + 1):
            for z in range(z0 + h - 1, z0 + h + r + 1):
                d = (x - cx) ** 2 + (y - cy) ** 2 + ((z - (z0 + h + 1)) * 1.3) ** 2
                if d <= r * r + 1 and rnd.random() > 0.12:
                    c = rnd.choice([PINK, PINK, (250, 190, 205), LEAF2]) if blossom else rnd.choice([LEAF, LEAF2, LEAF3])
                    m.put(x, y, z, c)


def lantern(m, x, y, z):
    m.put(x, y, z, LANTERN, glow=True)
    m.put(x, y, z + 1, (40, 30, 30))


def roof(m, x0, y0, x1, y1, z0, along_x=True, color=TILE, color2=TILE2, ridge=RIDGE, gold=False):
    """Chinese gable roof: overhanging eaves, tile stripes, a ridge with upturned ends."""
    if gold:
        color, color2, ridge = GOLD, GOLD2, (170, 120, 40)
    x0 -= 1; y0 -= 1; x1 += 1; y1 += 1
    span = (y1 - y0) if along_x else (x1 - x0)
    layers = span // 2
    for i in range(layers + 1):
        z = z0 + i
        a, b = ((y0 + i, y1 - i) if along_x else (x0 + i, x1 - i))
        if a >= b:
            break
        for s in range(x0 if along_x else y0, x1 if along_x else y1):
            for t in range(a, b):
                c = color if s % 2 else color2
                x, y = (s, t) if along_x else (t, s)
                m.put(x, y, z, mul(c, 0.9) if t in (a, b - 1) else c)
    top = z0 + layers
    if along_x:
        ym = (y0 + y1) // 2
        for x in range(x0 + 1, x1 - 1):
            m.put(x, ym, top, ridge)
        for x in (x0, x1 - 1):
            m.put(x, ym, top + 1, ridge)
            for y in (y0, y1 - 1):
                m.put(x, y, z0 + 1, ridge)
    else:
        xm = (x0 + x1) // 2
        for y in range(y0 + 1, y1 - 1):
            m.put(xm, y, top, ridge)
        for y in (y0, y1 - 1):
            m.put(xm, y, top + 1, ridge)
            for x in (x0, x1 - 1):
                m.put(x, y, z0 + 1, ridge)
    return top


def hall(m, x0, y0, x1, y1, z0, h, along_x, rnd, gold=False, wall=(226, 214, 196), lit=0.65):
    """A hall: stone base, walls, red columns, lattice windows, roof."""
    m.box(x0, y0, z0, x1, y1, z0 + 1, STONE if not gold else MARBLE)
    m.box(x0, y0, z0 + 1, x1, y1, z0 + 1 + h, wall, hollow=True)
    for x in range(x0, x1):
        for z in range(z0 + 1, z0 + 1 + h):
            if (x - x0) % 3 == 0:
                m.put(x, y1 - 1, z, RED)
            elif z < z0 + h:
                on = rnd.random() < lit
                m.put(x, y1 - 1, z, LIT if on else (PAPER if (x + z) % 2 else WOOD), glow=on)
    for y in range(y0, y1):
        for z in range(z0 + 1, z0 + 1 + h):
            if (y - y0) % 3 == 0:
                m.put(x1 - 1, y, z, RED)
            elif z < z0 + h and (y - y0) % 3 == 1:
                on = rnd.random() < lit
                m.put(x1 - 1, y, z, LIT if on else PAPER, glow=on)
    m.box(x0, y1 - 1, z0 + h, x1, y1, z0 + h + 1, TEAL)
    m.box(x1 - 1, y0, z0 + h, x1, y1, z0 + h + 1, TEAL)
    return roof(m, x0, y0, x1, y1, z0 + 1 + h, along_x, gold=gold)


# ---------------- homes ----------------
def siheyuan(seed, F=31):
    rnd = random.Random(seed)
    m = Model()
    m.box(0, 0, 0, F, F, 1, paving)
    S = F - 1
    for x in range(S):
        for y in range(S):
            if x in (0, S - 1) or y in (0, S - 1):
                for z in range(1, 4):
                    m.put(x, y, z, brick(x, y, z))
                m.put(x, y, 4, TILE2 if (x + y) % 2 else TILE)
    north = rnd.choice([7, 8])
    hall(m, 4, 2, S - 4, 2 + north, 1, 7, True, rnd)
    if rnd.random() < 0.8:
        hall(m, 2, 12, 8, S - 7, 1, 6, False, rnd)
    if rnd.random() < 0.8:
        hall(m, S - 8, 12, S - 2, S - 7, 1, 6, False, rnd)
    gx = rnd.choice([5, S - 11])
    m.clear(gx, S - 1, 1, gx + 4, S, 5)
    door = rnd.choice([RED, RED, (40, 70, 120)])
    m.box(gx, S - 1, 1, gx + 4, S, 5, door)
    m.put(gx + 1, S - 1, 3, GOLD); m.put(gx + 2, S - 1, 3, GOLD)
    m.box(gx - 1, S - 2, 5, gx + 5, S, 6, RED2)
    roof(m, gx - 1, S - 3, gx + 5, S, 6, True)
    lantern(m, gx - 2, S, 3); lantern(m, gx + 5, S, 3)
    tree(m, S // 2 - 1, S // 2 + 2, 1, h=6, r=4, rnd=rnd, blossom=rnd.random() < 0.35)
    if rnd.random() < 0.6:
        m.box(10, S - 9, 1, 12, S - 7, 3, (150, 90, 60)); m.put(10, S - 9, 3, LEAF2); m.put(11, S - 8, 3, LEAF)
    return m


def house(seed, F=25):
    rnd = random.Random(seed)
    m = Model()
    m.box(0, 0, 0, F, F, 1, grass)
    wall = rnd.choice([(232, 222, 204), (222, 200, 176), (210, 214, 220), (236, 214, 200)])
    tile = rnd.choice([((176, 80, 56), (150, 64, 46)), ((70, 104, 140), (58, 88, 120)), ((96, 120, 72), (80, 102, 60)),
                       ((120, 84, 140), (100, 70, 120))])
    W = rnd.choice([12, 14])
    x0, y0 = 3, 3
    m.box(x0, y0, 1, x0 + W, y0 + 12, 12, wall, hollow=True)
    for z in (3, 4, 8, 9):
        for x in range(x0 + 2, x0 + W - 1, 3):
            on = rnd.random() < 0.6
            m.put(x, y0 + 11, z, LIT if on else (90, 120, 150), glow=on)
        for y in (y0 + 2, y0 + 3, y0 + 7, y0 + 8):
            on = rnd.random() < 0.5
            m.put(x0 + W - 1, y, z, LIT if on else (90, 120, 150), glow=on)
    m.box(x0 + 5, y0 + 11, 1, x0 + 7, y0 + 12, 5, WOOD)
    m.box(x0, y0 + 11, 6, x0 + W, y0 + 13, 7, mul(wall, 0.8))
    roof(m, x0, y0, x0 + W, y0 + 12, 12, True, color=tile[0], color2=tile[1], ridge=mul(tile[1], 0.7))
    for x in range(0, F, 2):
        m.put(x, F - 1, 1, (200, 190, 170)); m.put(x, F - 1, 2, (200, 190, 170))
    for x in range(2, F - 6, 3):
        m.put(x, F - 4, 1, rnd.choice([(230, 90, 100), (240, 200, 80), (200, 120, 220)]))
    tree(m, F - 4, 5, 1, h=4, r=3, rnd=rnd, blossom=rnd.random() < 0.2)
    return m


def block(seed, F=25):
    rnd = random.Random(seed)
    m = Model()
    m.box(0, 0, 0, F, F, 1, paving)
    wall = rnd.choice([(206, 190, 166), (196, 196, 190), (214, 182, 160)])
    floors = rnd.choice([5, 6, 7])
    FH = 4
    x0, y0, x1, y1 = 2, 3, F - 2, F - 7
    m.box(x0, y0, 1, x1, y1, 1 + floors * FH, wall, hollow=True)
    for f in range(floors):
        z = 1 + f * FH
        m.box(x0, y1 - 1, z, x1, y1, z + 1, mul(wall, 0.85))
        for x in range(x0 + 2, x1 - 1, 3):
            for dz in (1, 2):
                on = rnd.random() < 0.45
                m.put(x, y1 - 1, z + dz, LIT if on else (70, 92, 120), glow=on)
                m.put(x + 1, y1 - 1, z + dz, LIT if on else (80, 104, 132), glow=on)
            if f > 0 and x % 6 == 1:
                m.box(x - 1, y1, z, x + 3, y1 + 2, z + 1, (150, 140, 128))
                m.put(x - 1, y1 + 1, z + 1, (150, 140, 128)); m.put(x + 2, y1 + 1, z + 1, (150, 140, 128))
                if rnd.random() < 0.5:
                    m.put(x, y1 + 1, z + 1, rnd.choice([(230, 90, 100), (90, 150, 220), LEAF2]))
        for y in range(y0 + 2, y1 - 1, 3):
            for dz in (1, 2):
                on = rnd.random() < 0.4
                m.put(x1 - 1, y, z + dz, LIT if on else (70, 92, 120), glow=on)
    top = 1 + floors * FH
    m.box(x0, y0, top, x1, y1, top + 1, (120, 110, 104))
    m.box(x0 + 4, y0 + 3, top + 1, x0 + 7, y0 + 6, top + 3, (150, 150, 150))
    m.box(x1 - 6, y0 + 4, top + 1, x1 - 4, y0 + 6, top + 2, (110, 110, 110))
    m.box(x0 + 9, y1 - 1, 1, x0 + 12, y1, 4, WOOD)
    tree(m, F - 3, F - 3, 1, h=3, r=2, rnd=rnd)
    return m


def villa(seed, F=38):
    rnd = random.Random(seed)
    m = Model()
    m.box(0, 0, 0, F, F, 1, grass)
    m.box(3, 3, 0, F - 3, F - 3, 1, lambda x, y, z: (226, 220, 210) if (x + y) % 2 else (214, 208, 198))
    accent = rnd.choice([(255, 95, 162), (255, 140, 190), (230, 80, 140)])
    px0 = rnd.choice([16, 18])
    m.box(px0, 20, 0, px0 + 13, 30, 1, lambda x, y, z: WATER2 if (x + y) % 3 else (110, 205, 235), glow="keep")
    m.box(5, 5, 1, 19, 17, 7, (244, 242, 238), hollow=True)
    m.box(12, 9, 7, 26, 17, 12, (244, 242, 238), hollow=True)
    for x in range(6, 18):
        for z in range(2, 6):
            m.put(x, 16, z, LIT if z < 5 else (120, 170, 200), glow=z < 5)
    for y in range(10, 16):
        for z in range(8, 11):
            m.put(25, y, z, (140, 200, 230) if (y + z) % 3 else LIT, glow=(y + z) % 3 == 0)
    for x in range(13, 25, 2):
        for z in range(8, 11):
            m.put(x, 16, z, LIT, glow=True)
    m.box(4, 4, 7, 20, 18, 8, accent)
    m.box(11, 8, 12, 27, 18, 13, (60, 60, 64))
    m.box(12, 17, 7, 26, 20, 8, (236, 232, 226))
    for x in (F - 6, F - 3):
        tree(m, x, 6, 1, h=7, r=2, rnd=rnd)
    for x in range(4, F - 4, 3):
        m.put(x, F - 2, 1, rnd.choice([(200, 120, 220), accent, (240, 200, 80)]))
    for x in (px0 - 2, px0 + 14):
        m.put(x, 31, 1, (60, 60, 64)); m.put(x, 31, 2, (255, 220, 150), glow=True)
    return m


def neon(seed, F=27):
    rnd = random.Random(seed)
    m = Model()
    m.box(0, 0, 0, F, F, 1, (60, 56, 70))
    cols = [(200, 108, 255), (80, 220, 255), (255, 90, 190)]
    rnd.shuffle(cols)
    H = rnd.choice([26, 30, 34])
    x0, y0, x1, y1 = 4, 4, F - 6, F - 6
    m.box(x0, y0, 1, x1, y1, H, (46, 42, 64), hollow=True)
    for z in range(3, H - 1, 2):
        for x in range(x0 + 1, x1 - 1):
            on = rnd.random() < 0.5
            m.put(x, y1 - 1, z, LIT if on else (90, 80, 130), glow=on)
        for y in range(y0 + 1, y1 - 1):
            on = rnd.random() < 0.5
            m.put(x1 - 1, y, z, (170, 200, 255) if on else (90, 80, 130), glow=on)
    for i, z in enumerate(range(8, H, 8)):
        c = cols[i % 3]
        m.box(x0, y1, z, x1, y1 + 1, z + 1, c, glow=True)
        m.box(x1, y0, z, x1 + 1, y1, z + 1, c, glow=True)
    m.box(x0 + 3, y1, 10, x1 - 3, y1 + 1, 14, cols[0], glow=True)
    m.box(x0 + 4, y0 + 4, H, x0 + 8, y0 + 8, H + 5, (80, 80, 96))
    m.put(x0 + 6, y0 + 6, H + 5, (255, 60, 60), glow=True)
    for x in range(1, F - 1, 4):
        m.put(x, F - 2, 1, cols[1], glow=True)
    return m


def lot(F, color=(122, 100, 76)):
    """An empty plot for sale: earth and a golden sign."""
    m = Model()
    c2 = mul(color, 0.92)
    m.box(0, 0, 0, F, F, 1, lambda x, y, z: color if (x + y) % 3 else c2)
    cx = F // 2
    for z in range(1, 6):
        m.put(cx, F - 4, z, WOOD)
    m.box(cx - 2, F - 4, 5, cx + 3, F - 3, 8, GOLD)
    return m


# ---------------- landmarks ----------------
def palace():
    """The Forbidden City: moat, red walls, corner towers, the Emperor's palace (north) and the Museum (south)."""
    rnd = random.Random(1)
    m = Model()
    W, H = 160, 240
    m.box(0, 0, 0, W, H, 1, lambda x, y, z: WATER if (x + 2 * y) % 5 else WATER2, glow="keep")
    m.box(10, 10, 0, W - 10, H - 10, 1, paving)
    x0, y0, x1, y1 = 10, 10, W - 10, H - 10
    for x in range(x0, x1):
        for y in range(y0, y1):
            if x - x0 < 3 or x1 - x < 4 or y - y0 < 3 or y1 - y < 4:
                for z in range(1, 12):
                    m.put(x, y, z, RED if (x + y + z) % 9 else RED2)
                m.put(x, y, 12, GOLD if (x + y) % 2 else GOLD2)
    for cx, cy in ((x0, y0), (x1 - 12, y0), (x0, y1 - 12), (x1 - 12, y1 - 12)):
        m.box(cx, cy, 1, cx + 12, cy + 12, 16, RED)
        roof(m, cx, cy, cx + 12, cy + 12, 16, True, gold=True)
    # Meridian gate (south)
    gx = W // 2 - 14
    m.box(gx, y1 - 10, 1, gx + 28, y1, 18, RED)
    for x in range(gx + 4, gx + 25, 8):
        m.clear(x, y1 - 1, 1, x + 4, y1, 8)
        m.box(x, y1 - 1, 1, x + 4, y1, 8, (60, 20, 20))
    roof(m, gx, y1 - 10, gx + 28, y1, 18, True, gold=True)
    # Museum (south): the great hall on a three-step marble terrace
    m.box(30, 140, 1, 130, 200, 2, MARBLE)
    m.box(36, 146, 2, 124, 194, 3, MARBLE2)
    m.box(42, 152, 3, 118, 188, 4, MARBLE)
    hall(m, 48, 158, 112, 182, 4, 12, True, rnd, gold=True)
    for x in range(40, 121, 8):
        m.put(x, 196, 2, (200, 196, 186)); m.put(x, 196, 3, (200, 196, 186))
    # dividing wall with a gate
    for x in range(x0, x1):
        if not (W // 2 - 8 < x < W // 2 + 8):
            for y in (118, 119):
                for z in range(1, 7):
                    m.put(x, y, z, RED)
                m.put(x, y, 7, GOLD)
    # Emperor's palace (north): main hall, two side halls and the imperial garden
    hall(m, 46, 70, 114, 100, 1, 11, True, rnd, gold=True)
    hall(m, 18, 64, 36, 108, 1, 8, False, rnd, gold=True)
    hall(m, 124, 64, 142, 108, 1, 8, False, rnd, gold=True)
    m.box(20, 18, 0, 140, 56, 1, grass)
    for i in range(14):
        tree(m, 26 + (i % 7) * 18, 26 + (i // 7) * 18, 1, h=5, r=4, rnd=rnd, blossom=i % 4 == 0)
    m.box(74, 28, 1, 86, 40, 2, MARBLE)
    m.box(76, 30, 2, 84, 38, 9, RED)
    roof(m, 76, 30, 84, 38, 9, True, gold=True)
    for x in range(30, 131, 20):
        lantern(m, x, 116, 3)
    return m


def tower(seed):
    """Torres Jingshan: a glass tower with a golden crown."""
    rnd = random.Random(seed)
    m = Model()
    F = 30
    m.box(0, 0, 0, F, F, 1, paving)
    H = 64
    m.box(3, 3, 1, 27, 27, H, (110, 160, 196), hollow=True)
    for z in range(2, H - 1):
        for i in range(3, 27):
            if z % 4 == 0:
                m.put(i, 26, z, (80, 118, 150)); m.put(26, i, z, (80, 118, 150))
            elif rnd.random() < 0.35 and i % 2:
                m.put(i, 26, z, LIT, glow=True)
            elif rnd.random() < 0.3 and i % 2:
                m.put(26, i, z, LIT, glow=True)
    m.box(7, 7, H, 23, 23, H + 3, GOLD)
    m.box(11, 11, H + 3, 19, 19, H + 7, GOLD2)
    m.put(15, 15, H + 8, (255, 80, 80), glow=True)
    m.box(11, 26, 1, 19, 28, 5, (60, 70, 90))
    return m


def council():
    """Consejo Supremo: the lakes with five pavilions."""
    rnd = random.Random(2)
    m = Model()
    W, H = 100, 240
    m.box(0, 0, 0, W, H, 1, grass)
    for cx, cy, rx, ry in ((50, 80, 34, 56), (52, 186, 30, 38)):
        for x in range(cx - rx, cx + rx):
            for y in range(cy - ry, cy + ry):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1:
                    m.put(x, y, 0, WATER if (x + y) % 4 else WATER2, glow="keep")
    for i in range(10):
        tree(m, 6 + (i % 2) * 88, 20 + i * 22, 1, h=6, r=3, rnd=rnd)
    for (ux, uy) in [(30.8, 31.2), (37.2, 31.2), (30.8, 43.2), (37.2, 43.2), (33.9, 51.4)]:
        px, py = int((ux - 30) * 10), int((uy - 30) * 10)
        m.box(px - 1, py - 1, 0, px + 22, py + 22, 1, paving)
        hall(m, px + 2, py + 2, px + 19, py + 19, 1, 6, True, rnd, gold=True, wall=(230, 220, 200))
        lantern(m, px, py + 21, 2); lantern(m, px + 21, py + 21, 2)
    m.box(46, 128, 0, 56, 160, 1, MARBLE)  # bridge between the lakes
    return m


def park():
    rnd = random.Random(3)
    m = Model()
    W, H = 120, 46
    m.box(0, 0, 0, W, H, 1, grass)
    for x in range(30, 90):  # Jingshan hill
        for y in range(4, 42):
            h = int(9 - math.hypot((x - 60) / 3.4, (y - 23) / 2.2))
            for z in range(1, max(1, h)):
                m.put(x, y, z, grass(x, y, z))
    hall(m, 54, 18, 66, 28, 8, 5, True, rnd, gold=True)
    for i in range(16):
        tree(m, 4 + i * 7 + rnd.randrange(3), rnd.choice([6, 38]), 1, h=4, r=3, rnd=rnd, blossom=i % 5 == 0)
    return m


def plaza():
    rnd = random.Random(4)
    m = Model()
    W, H = 110, 90
    m.box(0, 0, 0, W, H, 1, lambda x, y, z: (200, 190, 176) if (x // 5 + y // 5) % 2 else (188, 178, 164))
    m.box(45, 35, 1, 65, 55, 2, MARBLE)  # fountain
    m.box(47, 37, 2, 63, 53, 3, MARBLE2)
    m.box(49, 39, 2, 61, 51, 3, (110, 205, 235), glow="keep")
    m.box(54, 44, 3, 56, 46, 8, (150, 210, 240), glow="keep")
    for x in range(10, 101, 15):
        for y in (8, 82):
            for z in range(1, 7):
                m.put(x, y, z, (60, 50, 50))
            m.put(x, y, 7, LANTERN, glow=True); m.put(x, y, 8, LANTERN, glow=True)
    for x in range(20, 91, 14):
        m.box(x, 22, 1, x + 6, 24, 2, WOOD); m.box(x, 66, 1, x + 6, 68, 2, WOOD)
    for x in (6, 104):
        for y in (40, 50):
            tree(m, x, y, 1, h=4, r=3, rnd=rnd)
    return m
