"""
Inside the houses: the empty rooms (one per house level, plus the neon room of boosters and VIP, the Emperor's palace
and the Council's houses) and the furniture people buy to fill them. All original voxel models in the style of
core/city/kit.py.

Every room starts empty. Furniture stands on a grid of tiles (TILE voxels each) or hangs on one of the two back
walls. Run `python -m core.city.furniture` after changing anything here: it draws every room and every piece (in
each rotation, day and night) into web/public/city/home.
"""

import json
import math
import os
import random

from core.city.voxel import Model, mix, mul

TILE = 8  # voxels per floor tile
WALL_H = 26  # wall height in voxels
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "web", "public", "city", "home")

WOOD, WOOD2, DARK = (150, 98, 58), (120, 76, 44), (70, 48, 36)
LIT = (255, 214, 120)
CYAN, MAGENTA, VIOLET, LIME = (40, 240, 255), (255, 50, 200), (150, 80, 255), (150, 255, 90)
LACQ, GOLD, JADE, PORC, COBALT = (170, 28, 34), (232, 186, 70), (70, 150, 120), (236, 240, 248), (40, 70, 170)


# ---------------- the rooms ----------------
def planks(x, y, a=WOOD, b=WOOD2):
    row = y // 3
    return mul(a if row % 2 else mix(a, b, 0.35), 0.8 if (x + row * 7) % 13 == 0 else 1)


def marble(x, y):
    base = (226, 222, 214) if ((x // TILE) + (y // TILE)) % 2 else (200, 196, 190)
    return mul(base, 0.96) if (x * 7 + y * 3) % 11 == 0 else base


def oak(x, y):
    return planks(x, y, (196, 160, 116), (172, 136, 96))


def slate(x, y):
    base = (58, 60, 70) if ((x // TILE) + (y // TILE)) % 2 else (66, 68, 80)
    return mul(base, 1.18) if (x + 2 * y) % 17 == 0 else base


def neon_floor(x, y):
    if x % (2 * TILE) == 0 or y % (2 * TILE) == 0:
        return (60, 200, 230) if (x + y) % 4 < 2 else (40, 140, 180)
    return (44, 38, 70) if ((x // TILE) + (y // TILE)) % 2 else (52, 44, 82)


def view(w, h, night, seed, high=False):
    """What you see through a window: sky and a skyline of our own (pixel colors by [column][row from the bottom]).
    high: from up a tower, the city lies low."""
    rnd = random.Random(seed)
    top, low = ((14, 18, 52), (44, 40, 96)) if night else ((96, 170, 230), (190, 224, 240))
    cols = [[mix(top, low, k / max(1, h - 1) * -1 + 1) for k in range(h)] for _ in range(w)]
    x = 0
    while x < w:
        bw, bh = rnd.randint(2, 5), (rnd.randint(2, max(3, h // 3)) if high else rnd.randint(h // 4, h * 3 // 4))
        shade = (30, 30, 52) if night else rnd.choice([(150, 160, 180), (130, 140, 166), (170, 176, 190)])
        for i in range(x, min(w, x + bw)):
            for k in range(bh):
                lit = night and rnd.random() < 0.18 and 0 < k < bh - 1
                cols[i][k] = (255, 214, 120) if lit else shade
        x += bw
    if night:
        for _ in range(w * h // 40):
            i, k = rnd.randrange(w), rnd.randrange(h // 2, h)
            if cols[i][k][0] < 60:
                cols[i][k] = (230, 230, 255)
    return cols


def window(m, wall, a, z0, w, h, night, frame=(240, 236, 228), lattice=None, mullion=None, high=False):
    """mullion: a thin frame bar every that many voxels (the glass walls of the penthouses)."""
    V = view(w, h, night, a * 7 + w, high)
    for i in range(-1, w + 1):
        for k in range(-1, h + 1):
            edge = i in (-1, w) or k in (-1, h)
            bar = (lattice and (i % 4 == 0 or k % 4 == 0)) or (mullion and i > 0 and i % mullion == 0)
            c = frame if edge else ((lattice or frame) if bar else V[i][k])
            p = (a + i, 0, z0 + k) if wall == "y" else (0, a + i, z0 + k)
            m.put(*p, c, glow=False if (edge or bar) else (True if night else "keep"))
    for i in range(-2, w + 2):  # sill
        m.put(*((a + i, 1, z0 - 2) if wall == "y" else (1, a + i, z0 - 2)), frame)


def strip(m, wall, a, b, z, c):
    for i in range(a, b):
        m.put(*((i, 1, z) if wall == "y" else (1, i, z)), c, glow="neon")


# kind: name, size in tiles, floor, wall color, trim, windows [(wall, from voxel, z, width, height)], extras
ROOMS = {
    "nivel1": {"name": "Estudio", "w": 6, "d": 6, "floor": planks, "wall": (214, 196, 170), "trim": (150, 110, 80),
               "windows": [("y", 18, 9, 14, 11)]},
    "nivel2": {"name": "Casa", "w": 9, "d": 8, "floor": planks, "wall": (196, 210, 200), "trim": (90, 110, 100),
               "windows": [("y", 30, 9, 16, 12), ("x", 40, 9, 14, 12)]},
    "nivel3": {"name": "Mansión", "w": 12, "d": 10, "floor": marble, "wall": (150, 40, 44), "trim": (220, 180, 80),
               "windows": [("y", 34, 7, 26, 15), ("x", 46, 7, 20, 15)], "frame": (220, 180, 80)},
    "neon": {"name": "Loft neón", "w": 15, "d": 13, "floor": neon_floor, "wall": (52, 40, 86), "trim": (30, 24, 48),
             "windows": [("y", 46, 6, 44, 16)], "frame": CYAN, "neon": True},
    "palacio": {"name": "Palacio Imperial", "w": 16, "d": 13, "floor": marble, "wall": (150, 36, 40), "trim": GOLD,
                "windows": [("y", 24, 6, 24, 16), ("y", 84, 6, 24, 16), ("x", 64, 6, 24, 16)], "frame": LACQ,
                "lattice": LACQ},
    "consejo": {"name": "Residencia del Consejo", "w": 10, "d": 9, "floor": planks, "wall": (150, 36, 40), "trim": GOLD,
                "windows": [("y", 34, 7, 20, 14), ("x", 44, 7, 16, 14)], "frame": LACQ, "lattice": LACQ},
    # The apartments of the Torres Jingshan: a modern flat and, at the top of each tower, the penthouse with glass walls.
    "piso": {"name": "Apartamento", "w": 8, "d": 7, "floor": oak, "wall": (226, 224, 218), "trim": (64, 68, 78),
             "windows": [("y", 26, 5, 30, 18), ("x", 30, 8, 14, 13)], "frame": (64, 68, 78), "high": True},
    "penthouse": {"name": "Penthouse", "w": 13, "d": 11, "floor": slate, "wall": (40, 42, 52), "trim": (20, 22, 28),
              "windows": [("y", 4, 3, 70, 21), ("x", 4, 3, 60, 21)], "frame": (24, 26, 34), "mullion": 10,
              "high": True, "glow": LIT},
}
LEVELS = ["nivel1", "nivel2", "nivel3"]


def Room(kind: str, night=False) -> Model:
    R = ROOMS[kind]
    W, D = R["w"] * TILE, R["d"] * TILE
    m = Model()
    for x in range(W):
        for y in range(D):
            m.put(x, y, 0, R["floor"](x, y))
    m.box(0, 0, 1, W, 1, WALL_H, R["wall"])
    m.box(0, 0, 1, 1, D, WALL_H, mul(R["wall"], 0.92))
    m.box(0, 0, 1, W, 2, 3, R["trim"])
    m.box(0, 0, 1, 2, D, 3, R["trim"])
    for wall, a, z, w, h in R["windows"]:
        window(m, wall, a, z, w, h, night, R.get("frame", (240, 236, 228)), R.get("lattice"), R.get("mullion"), R.get("high", False))
    if R.get("glow"):  # a warm line of light along the ceiling
        strip(m, "y", 2, W, WALL_H - 1, R["glow"])
        strip(m, "x", 2, D, WALL_H - 1, R["glow"])
    if R.get("neon"):
        strip(m, "y", 2, W, WALL_H - 1, MAGENTA)
        strip(m, "x", 2, D, WALL_H - 1, CYAN)
        strip(m, "y", 2, W, 3, CYAN)
        strip(m, "x", 2, D, 3, MAGENTA)
    return m


def WindowTiles(kind: str) -> dict:
    """Wall tiles a window takes, where nothing can hang: {"x": {tiles}, "y": {tiles}}."""
    Out = {"x": set(), "y": set()}
    for wall, a, z, w, h in ROOMS[kind]["windows"]:
        for t in range((a - 1) // TILE, (a + w) // TILE + 1):
            Out[wall].add(t)
    return Out


# ---------------- furniture (local voxels: the footprint starts at 0, 0) ----------------
T = TILE


def bed(m, color=(90, 120, 190)):
    m.box(1, 1, 1, 15, 23, 4, WOOD)
    m.box(1, 1, 4, 15, 23, 6, (240, 238, 232))
    m.box(1, 8, 6, 15, 23, 7, color)
    m.box(3, 2, 6, 13, 6, 8, (250, 250, 250))
    m.box(1, 0, 1, 15, 1, 11, WOOD2)


def table(m, w=1, d=1, color=WOOD, h=7):
    m.box(1, 1, h - 1, w * T - 1, d * T - 1, h, color)
    for a, b in [(1, 1), (w * T - 2, 1), (1, d * T - 2), (w * T - 2, d * T - 2)]:
        m.box(a, b, 1, a + 1, b + 1, h - 1, mul(color, 0.7))


def chair(m, color=(180, 70, 60)):
    m.box(2, 2, 4, 6, 6, 5, color)
    m.box(2, 2, 1, 3, 3, 4, WOOD2)
    m.box(5, 5, 1, 6, 6, 4, WOOD2)
    m.box(2, 5, 1, 3, 6, 4, WOOD2)
    m.box(5, 2, 1, 6, 3, 4, WOOD2)
    m.box(2, 1, 5, 6, 2, 10, mul(color, 0.85))


def plant(m, big=False, seed=1):
    x, y = 4, 4
    m.box(x - 2, y - 2, 1, x + 2, y + 2, 4, (190, 110, 70))
    rnd = random.Random(seed)
    top = 12 if big else 8
    for z in range(4, top):
        r = 1 + (2 if z > 5 else 0) + (1 if big and 7 < z < top - 1 else 0)
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r and rnd.random() < 0.8:
                    m.put(x + dx, y + dy, z, rnd.choice([(70, 140, 70), (90, 170, 80), (60, 120, 64)]))


def lamp(m):
    m.box(3, 3, 1, 5, 5, 2, DARK)
    m.box(4, 4, 2, 5, 5, 14, DARK)
    m.box(2, 2, 14, 6, 6, 18, LIT, glow=True)


def rug(m, w, d, a, b, medallion=None):
    for x in range(1, w * T - 1):
        for y in range(1, d * T - 1):
            edge = x in (1, w * T - 2) or y in (1, d * T - 2)
            m.put(x, y, 1, b if edge or (x + y) % 6 == 0 else a)
    if medallion:
        cx, cy = w * T // 2, d * T // 2
        for r in range(2, min(w, d) * T // 2 - 2, 3):
            for s in range(64):
                m.put(int(cx + r * math.cos(s / 10.2)), int(cy + r * math.sin(s / 10.2)), 1, medallion)


def sofa(m, w=3, color=(170, 60, 70)):
    m.box(1, 1, 1, w * T - 1, 7, 5, color)
    m.box(1, 1, 5, w * T - 1, 3, 11, mul(color, 0.88))
    m.box(1, 1, 5, 3, 7, 8, mul(color, 0.8))
    m.box(w * T - 3, 1, 5, w * T - 1, 7, 8, mul(color, 0.8))


def shelf(m, w=2, seed=3):
    m.box(1, 1, 1, w * T - 1, 4, 22, WOOD2)
    rnd = random.Random(seed)
    for z in (3, 8, 13, 18):
        for i in range(2, w * T - 2):
            if rnd.random() < 0.8:
                for k in range(rnd.choice([3, 3, 4])):
                    m.put(i, 4, z + k, rnd.choice([(180, 60, 60), (60, 100, 160), (220, 190, 90), (80, 140, 90), (230, 230, 220)]))


def medal_case(m):
    """La Vitrina de medallas: a cabinet with medals on red velvet (the website shows the owner's on a click)."""
    W = 2 * T
    m.box(1, 1, 1, W - 1, 6, 5, WOOD2)  # the cabinet underneath
    m.box(2, 5, 2, W - 2, 6, 4, mul(WOOD2, 0.8))
    m.box(1, 1, 5, W - 1, 2, 23, (120, 22, 30))  # velvet back
    for x in (1, W - 2):  # posts
        m.box(x, 1, 5, x + 1, 6, 23, WOOD2)
    m.box(1, 1, 23, W - 1, 6, 25, WOOD2)  # top
    for z in (11, 17):  # thin shelves
        m.box(2, 2, z, W - 2, 6, z + 1, WOOD)
    Rims = [(242, 193, 78), (214, 220, 228), (200, 124, 62)]
    for k, z in enumerate((5, 11, 17)):
        for j, x in enumerate((3, 8)):
            c = Rims[(j + k) % 3]
            m.box(x, 2, z + 1, x + 5, 4, z + 6, c)  # a medal standing on the shelf
            m.box(x + 1, 3, z + 2, x + 4, 4, z + 5, mul(c, 0.82))
            m.put(x + 2, 3, z + 3, (170, 26, 36))


def tv(m):
    m.box(1, 1, 1, 2 * T - 1, 6, 6, DARK)
    m.box(2, 2, 6, 2 * T - 2, 3, 16, (30, 30, 36))
    m.box(3, 3, 7, 2 * T - 3, 4, 15, (90, 160, 220), glow=True)


def kitchen(m, w=3):
    m.box(0, 1, 1, w * T - 8, 7, 9, (236, 232, 224))
    m.box(0, 1, 9, w * T - 8, 7, 10, (90, 90, 96))
    m.box(4, 2, 10, 8, 5, 11, (60, 60, 64))
    m.box(0, 1, 15, w * T - 8, 6, 22, (236, 232, 224))
    m.box(w * T - 8, 1, 1, w * T, 7, 24, (220, 224, 230))


def fireplace(m):
    m.box(0, 1, 1, 2 * T, 6, 18, (170, 160, 150))
    m.box(4, 5, 1, 2 * T - 4, 6, 9, (40, 30, 30))
    for i in range(5, 2 * T - 5):
        m.put(i, 6, 1, (255, 140, 40), glow=True)
        m.put(i, 6, 2, (255, 190, 80), glow=True)
    m.box(0, 1, 18, 2 * T, 7, 19, WOOD2)


def folding_screen(m, w=2):
    for p in range(w * 2):
        off = p % 2
        m.box(p * 4, 3 + off, 1, p * 4 + 4, 4 + off, 20, (170, 30, 40))
        m.box(p * 4 + 1, 4 + off, 4, p * 4 + 3, 5 + off, 17, (240, 210, 150))


def gaming(m):
    m.box(0, 1, 7, 3 * T, 7, 8, (30, 30, 40))
    for a, b in [(1, 1), (3 * T - 2, 1), (1, 6), (3 * T - 2, 6)]:
        m.box(a, b, 1, a + 1, b + 1, 7, (60, 60, 70))
    m.box(0, 6, 6, 3 * T, 7, 7, CYAN, glow="neon")
    for i, c in enumerate([CYAN, MAGENTA, CYAN]):
        m.box(1 + i * 8, 2, 9, 7 + i * 8, 3, 15, (20, 20, 26))
        m.box(2 + i * 8, 3, 10, 6 + i * 8, 4, 14, c, glow="neon")
    m.box(9, 10, 1, 14, 15, 5, (40, 40, 52))
    m.box(9, 14, 5, 14, 15, 13, MAGENTA, glow="neon")


def arcade(m, c=CYAN):
    m.box(1, 1, 1, 7, 7, 20, (26, 24, 40))
    m.box(2, 7, 11, 6, 8, 17, c, glow="neon")
    m.box(1, 7, 18, 7, 8, 20, MAGENTA, glow="neon")
    m.box(2, 7, 8, 6, 9, 9, (60, 60, 80))


def jukebox(m):
    """A record player on its cabinet: the record spins in the house while a song plays."""
    m.box(1, 1, 1, 7, 7, 10, (128, 76, 44))
    m.box(1, 1, 10, 7, 7, 11, (96, 54, 30))
    m.box(2, 7, 3, 6, 8, 9, (200, 150, 70), glow=True)  # the lit grille
    for x in range(2, 6):
        m.put(x, 7, 6, (90, 50, 30))
    for x in range(1, 7):
        for y in range(1, 7):
            r = (x + 0.5 - 4) ** 2 + (y + 0.5 - 4) ** 2
            if r <= 7.5:
                m.put(x, y, 11, (180, 40, 50) if r <= 1.2 else (24, 22, 26))
    m.box(6, 1, 11, 7, 2, 13, (200, 200, 210))  # the arm
    m.put(5, 2, 12, (200, 200, 210))


def holo_table(m):
    m.box(2, 2, 1, 2 * T - 2, 2 * T - 2, 5, (30, 30, 44))
    m.box(2, 2, 5, 2 * T - 2, 2 * T - 2, 6, (40, 200, 230), glow="neon")
    cx, cy = T, T
    for z in range(8, 16):
        for d in (-3, 3):
            m.put(cx + d, cy - 3, z, CYAN, glow=True)
            m.put(cx + d, cy + 3, z, CYAN, glow=True)
    for d in range(-3, 4):
        for z in (8, 15):
            for p in ((cx + d, cy - 3), (cx + d, cy + 3), (cx - 3, cy + d), (cx + 3, cy + d)):
                m.put(*p, z, CYAN, glow=True)


def neon_sofa(m, w=3, c=(110, 70, 180)):
    sofa(m, w, c)
    m.box(1, 7, 1, w * T - 1, 8, 2, MAGENTA, glow="neon")
    for n, i in enumerate(range(4, w * T - 4, 6)):
        m.box(i, 3, 5, i + 3, 5, 8, [CYAN, MAGENTA, LIME][n % 3])


def pod_bed(m):
    # a light shell with a hood over the head end, so it reads on the dark penthouse floor (day and night)
    SHELL, EDGE = (214, 218, 234), (150, 156, 182)
    m.box(1, 1, 1, 2 * T - 1, 3 * T - 1, 4, SHELL)
    m.box(1, 1, 1, 2 * T - 1, 3 * T - 1, 2, EDGE)
    m.box(2, 2, 4, 2 * T - 2, 3 * T - 2, 5, (120, 104, 214))
    m.box(2, 10, 5, 2 * T - 2, 3 * T - 2, 6, (80, 140, 236))
    m.box(3, 3, 5, 2 * T - 3, 7, 7, (240, 240, 252))
    for x0 in (1, 2 * T - 3):
        m.box(x0, 1, 4, x0 + 2, 10, 12, SHELL)
    m.box(1, 1, 4, 2 * T - 1, 3, 12, SHELL)
    m.box(1, 1, 12, 2 * T - 1, 10, 13, SHELL)
    m.box(1, 9, 11, 2 * T - 1, 10, 12, CYAN, glow="neon")
    m.box(1, 3 * T - 1, 1, 2 * T - 1, 3 * T, 2, CYAN, glow="neon")


def led_tree(m, seed=2):
    x, y = 4, 4
    m.box(x - 2, y - 2, 1, x + 2, y + 2, 4, (40, 40, 52))
    rnd = random.Random(seed)
    for z in range(4, 15):
        r = 3 if 6 < z < 13 else 2
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r and rnd.random() < 0.55:
                    m.put(x + dx, y + dy, z, rnd.choice([CYAN, VIOLET, MAGENTA]), glow=True)


def bar(m, w=4):
    m.box(0, 1, 1, w * T, 7, 10, (40, 34, 64))
    m.box(0, 7, 2, w * T, 8, 3, CYAN, glow="neon")
    m.box(0, 1, 10, w * T, 7, 11, (210, 210, 240))
    rnd = random.Random(5)
    for i in range(1, w * T - 1, 2):
        c = rnd.choice([MAGENTA, CYAN, LIME, VIOLET, (255, 200, 60)])
        m.box(i, 2, 11, i + 1, 3, 13 + rnd.randint(0, 2), c, glow="neon")


def column(m):
    x, y = 3, 3
    m.box(x - 1, y - 1, 1, x + 3, y + 3, 2, (200, 190, 170))
    m.box(x, y, 2, x + 2, y + 2, WALL_H, LACQ)
    for z in (6, WALL_H - 3):
        m.box(x, y, z, x + 2, y + 2, z + 1, GOLD)


def vase(m, big=True):
    x, y = 4, 4
    prof = [2, 3, 3, 3, 2, 2, 1, 1, 2] if big else [1, 2, 2, 1, 1, 2]
    for z, r in enumerate(prof):
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r + 1:
                    c = COBALT if (z + dx + dy) % 3 == 0 and 0 < z < len(prof) - 1 else PORC
                    m.put(x + dx, y + dy, z + 1, c)


def standing_lantern(m):
    x, y = 4, 4
    m.box(x - 1, y - 1, 1, x + 1, y + 1, 2, (90, 50, 30))
    m.box(x, y, 2, x + 1, y + 1, 10, (90, 50, 30))
    m.box(x - 2, y - 2, 10, x + 2, y + 2, 16, (240, 70, 50), glow=True)
    m.box(x - 2, y - 2, 16, x + 2, y + 2, 17, GOLD)
    m.box(x - 2, y - 2, 9, x + 2, y + 2, 10, GOLD)


def throne(m):
    S = 3 * T
    m.box(0, 0, 1, S, S, 3, (200, 190, 170))
    m.box(6, 4, 3, S - 6, 13, 8, GOLD)
    m.box(6, 4, 8, S - 6, 6, 20, GOLD)
    m.box(9, 5, 10, S - 9, 6, 18, LACQ)
    m.box(4, 4, 8, 7, 13, 12, GOLD)
    m.box(S - 7, 4, 8, S - 4, 13, 12, GOLD)
    m.box(8, 7, 8, S - 8, 12, 9, LACQ)
    for d in (4, S - 6):
        m.box(d, 4, 20, d + 2, 6, 23, JADE)


def tea_table(m):
    m.box(4, 4, 1, 2 * T - 4, 2 * T - 4, 4, (70, 36, 30))
    m.box(4, 4, 4, 2 * T - 4, 2 * T - 4, 5, (110, 50, 40))
    for cx, cy in [(6, 6), (9, 7), (8, 9)]:
        m.box(cx, cy, 5, cx + 2, cy + 2, 7, PORC)
    for cx, cy in [(0, 6), (2 * T - 4, 6), (6, 2 * T - 4), (6, 0)]:
        m.box(cx, cy, 1, cx + 4, cy + 4, 2, (200, 60, 60))


def bonsai(m):
    x, y = 4, 4
    m.box(x - 3, y - 2, 1, x + 3, y + 2, 3, JADE)
    m.box(x, y, 3, x + 1, y + 1, 7, (110, 80, 50))
    m.box(x + 1, y, 6, x + 3, y + 1, 7, (110, 80, 50))
    for dx, dy, dz in [(-2, 0, 7), (-1, 1, 8), (0, -1, 8), (2, 0, 7), (3, 1, 7), (1, 0, 9), (-2, -1, 8), (2, 1, 8)]:
        m.put(x + dx, y + dy, dz, (80, 140, 80))
        m.put(x + dx + 1, y + dy, dz, (90, 160, 90))


# Wall pieces are built for the right-hand wall (x runs along it, the wall is at y = 0) and turned for the other one.
def picture(m, w=2):
    """El Cuadro: the frame; the website draws the uploaded image inside it."""
    W, Z0, Hh = w * T - 2, 9, 10
    for i in range(-1, W + 1):
        for k in range(-1, Hh + 1):
            edge = i in (-1, W) or k in (-1, Hh)
            m.put(i + 1, 1, Z0 + k, (200, 160, 70) if edge else (236, 230, 220))


def scroll(m):
    for i in range(4):
        for k in range(12):
            c = (30, 26, 24) if i in (1, 2) and k % 3 and 1 < k < 11 else (240, 232, 210)
            m.put(2 + i, 1, 8 + k, c)
    for i in range(-1, 5):
        m.put(2 + i, 1, 20, (110, 60, 40))
        m.put(2 + i, 1, 7, (110, 60, 40))


FONT = {"L": ["#  ", "#  ", "#  ", "#  ", "###"], "O": ["###", "# #", "# #", "# #", "###"],
        "J": ["  #", "  #", "  #", "# #", "###"], "I": ["###", " # ", " # ", " # ", "###"]}


def neon_word(m, word="LOJI", c=MAGENTA, s=2, z0=10):
    x = 1
    for ch in word:
        for k, row in enumerate(FONT[ch]):
            for i, px in enumerate(row):
                if px == "#":
                    for u in range(s):
                        for v in range(s):
                            m.put(x + i * s + u, 1, z0 + (4 - k) * s + v, c, glow="neon")
        x += 4 * s


def neon_ring(m, c=CYAN, r=6):
    for s in range(80):
        i, k = int(round(r * math.cos(s / 12.7))), int(round(r * math.sin(s / 12.7)))
        m.put(T + i, 1, 14 + k, c, glow="neon")


def Make(fn, *a, **k):
    m = Model()
    fn(m, *a, **k)
    return m


# id: (name, price, kind, (w, d) in tiles, model)
CATALOG = {
    # Basics
    "cama": ("Cama", 1200, "floor", (2, 3), lambda: Make(bed)),
    "cama-roja": ("Cama roja", 1400, "floor", (2, 3), lambda: Make(bed, (170, 40, 50))),
    "mesa": ("Mesa", 700, "floor", (1, 1), lambda: Make(table)),
    "mesa-comedor": ("Mesa de comedor", 1200, "floor", (2, 2), lambda: Make(table, 2, 2)),
    "silla": ("Silla", 500, "floor", (1, 1), lambda: Make(chair)),
    "silla-verde": ("Silla verde", 500, "floor", (1, 1), lambda: Make(chair, (90, 140, 120))),
    "sofa": ("Sofá", 1500, "floor", (3, 1), lambda: Make(sofa)),
    "sofa-crema": ("Sofá crema", 1800, "floor", (3, 1), lambda: Make(sofa, 3, (230, 200, 120))),
    "libreria": ("Librería", 1200, "floor", (2, 1), lambda: Make(shelf)),
    "tele": ("Tele", 1500, "floor", (2, 1), lambda: Make(tv)),
    "cocina": ("Cocina", 2500, "floor", (3, 1), lambda: Make(kitchen)),
    "planta": ("Planta", 500, "floor", (1, 1), lambda: Make(plant)),
    "planta-grande": ("Planta grande", 800, "floor", (1, 1), lambda: Make(plant, True, 7)),
    "lampara": ("Lámpara de pie", 600, "floor", (1, 1), lambda: Make(lamp)),
    "chimenea": ("Chimenea", 2500, "floor", (2, 1), lambda: Make(fireplace)),
    "alfombra-roja": ("Alfombra roja", 600, "rug", (3, 3), lambda: Make(rug, 3, 3, (200, 120, 90), (160, 80, 60))),
    "alfombra-azul": ("Alfombra azul", 600, "rug", (4, 3), lambda: Make(rug, 4, 3, (90, 120, 160), (60, 80, 120))),
    "cuadro": ("Cuadro", 2500, "wall", (2, 1), lambda: Make(picture)),
    "tocadiscos": ("Tocadiscos", 2500, "floor", (1, 1), lambda: Make(jukebox)),
    "vitrina-medallas": ("Vitrina de medallas", 2000, "floor", (2, 1), lambda: Make(medal_case)),
    # Chinese
    "biombo": ("Biombo", 1200, "floor", (2, 1), lambda: Make(folding_screen)),
    "jarron": ("Jarrón de porcelana", 800, "floor", (1, 1), lambda: Make(vase)),
    "jarron-pequeno": ("Jarrón pequeño", 500, "floor", (1, 1), lambda: Make(vase, False)),
    "farol": ("Farol chino", 900, "floor", (1, 1), lambda: Make(standing_lantern)),
    "mesa-te": ("Mesa de té", 1500, "floor", (2, 2), lambda: Make(tea_table)),
    "bonsai": ("Bonsái", 700, "floor", (1, 1), lambda: Make(bonsai)),
    "columna": ("Columna lacada", 900, "floor", (1, 1), lambda: Make(column)),
    "trono": ("Trono del Dragón", 2500, "floor", (3, 3), lambda: Make(throne)),
    "alfombra-imperial": ("Alfombra imperial", 1500, "rug", (5, 5), lambda: Make(rug, 5, 5, (170, 30, 40), GOLD, GOLD)),
    "pergamino": ("Pergamino", 700, "wall", (1, 1), lambda: Make(scroll)),
    # Neon
    "setup-gamer": ("Setup gamer", 2500, "floor", (3, 2), lambda: Make(gaming)),
    "arcade": ("Máquina arcade", 2000, "floor", (1, 1), lambda: Make(arcade)),
    "arcade-verde": ("Arcade verde", 2000, "floor", (1, 1), lambda: Make(arcade, LIME)),
    "barra": ("Barra neón", 2500, "floor", (4, 1), lambda: Make(bar)),
    "mesa-holo": ("Mesa holograma", 2200, "floor", (2, 2), lambda: Make(holo_table)),
    "sofa-neon": ("Sofá neón", 1800, "floor", (3, 1), lambda: Make(neon_sofa)),
    "cama-capsula": ("Cama cápsula", 2000, "floor", (2, 3), lambda: Make(pod_bed)),
    "arbol-led": ("Árbol LED", 900, "floor", (1, 1), lambda: Make(led_tree)),
    "alfombra-neon": ("Alfombra neón", 800, "rug", (4, 4), lambda: Make(rug, 4, 4, (60, 40, 110), MAGENTA)),
    "letrero-loji": ("Letrero LOJI", 2000, "wall", (4, 1), lambda: Make(neon_word)),
    "aro-neon": ("Aro de neón", 1000, "wall", (2, 1), lambda: Make(neon_ring)),
}
# Every piece 300 dearer (December 2026, against inflation).
RAISE = 300
CATALOG = {K: (V[0], V[1] + RAISE if V[1] else 0, *V[2:]) for K, V in CATALOG.items()}
GROUPS = [("Básicos", ["cama", "cama-roja", "mesa", "mesa-comedor", "silla", "silla-verde", "sofa", "sofa-crema", "libreria",
                       "tele", "cocina", "planta", "planta-grande", "lampara", "chimenea", "alfombra-roja", "alfombra-azul",
                       "cuadro", "tocadiscos", "vitrina-medallas"]),
          ("Chino", ["biombo", "jarron", "jarron-pequeno", "farol", "mesa-te", "bonsai", "columna", "trono",
                     "alfombra-imperial", "pergamino"]),
          ("Neón", ["setup-gamer", "arcade", "arcade-verde", "barra", "mesa-holo", "sofa-neon", "cama-capsula",
                    "arbol-led", "alfombra-neon", "letrero-loji", "aro-neon"])]


def Footprint(item: str, rot: int) -> tuple[int, int]:
    w, d = CATALOG[item][3]
    return (d, w) if rot % 2 else (w, d)


def Rotate(m: Model, w: int, d: int, rot: int) -> Model:
    """Turns a floor piece a quarter at a time inside its footprint (w x d tiles before turning)."""
    Out = m
    for _ in range(rot % 4):
        Wv = w * T
        n = Model()
        for (x, y, z), v in Out.v.items():  # the back (y = 0) turns to x = 0, the front to +x
            n.v[(y, Wv - 1 - x, z)] = v
        Out, w, d = n, d, w
    return Out


def OtherWall(m: Model) -> Model:
    """A wall piece moved from the right-hand wall (y = 0) to the left-hand one (x = 0)."""
    n = Model()
    for (x, y, z), v in m.v.items():
        n.v[(y, x, z)] = v
    return n


def Sprites(night: bool):
    """name -> Model: every room and every piece in every way it can stand."""
    Out = {f"room:{K}": Room(K, night) for K in ROOMS}
    for Id, (_, _, Kind, (w, d), Fn) in CATALOG.items():
        M = Fn()
        if Kind == "wall":
            Out[f"item:{Id}:y"] = M
            Out[f"item:{Id}:x"] = OtherWall(M)
        else:
            for r in range(2):  # the two ways that face the viewer (turned twice more, you'd see its back)
                Out[f"item:{Id}:{r}"] = Rotate(M, w, d, r)
    return Out


def Build(out: str = OUT):
    from PIL import Image

    from core.city.sprites import Pack
    from core.city.voxel import Render

    Day, Night, Anchor = {}, {}, {}
    for Name, M in Sprites(False).items():
        Day[Name], Anchor[Name] = Render(M, False)
    for Name, M in Sprites(True).items():
        Night[Name], _ = Render(M, True)
    Sizes = {N: (max(Day[N].width, Night[N].width), max(Day[N].height, Night[N].height)) for N in Day}
    Pos, H = Pack(Sizes)
    W = max(Pos[N][0] + Sizes[N][0] for N in Pos)
    os.makedirs(out, exist_ok=True)
    for Kind, Images in (("day", Day), ("night", Night)):
        Sheet = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for N, I in Images.items():
            Sheet.paste(I, Pos[N])
        Sheet.save(os.path.join(out, f"{Kind}.png"), optimize=True)
    Atlas = {"tile": TILE, "sprites": {N: [*Pos[N], *Sizes[N], *Anchor[N]] for N in Pos}}
    with open(os.path.join(out, "atlas.json"), "w") as f:
        json.dump(Atlas, f, separators=(",", ":"))
    return Atlas


if __name__ == "__main__":
    A = Build()
    print(f"{len(A['sprites'])} sprites -> {OUT}")
