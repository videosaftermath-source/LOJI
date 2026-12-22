"""
The Plaza, from the pictures the owner chose (core/city/assets/plaza/): the square with the shops, the boardwalk by the
water and the two piers, by day and by night, and its Christmas version (snow, the tree in place of the fountain).

The pictures were turned into pixel art at the avatars' scale (1024x576, one pixel of the map is one pixel of a mini
avatar), the made-up letters on the signs were redrawn with real ones and the people painted in the picture were
taken out (they looked like players). This file only cuts them up for the website:

- ground_day.png / ground_night.png: the whole picture;
- props_day.png / props_night.png: the things you can walk behind (trees, lamps, benches, the fountain…), cut out of
  that same picture, pixel for pixel, so they sit on it with no seam. Which pixels belong to which thing is in
  <name>_adornos.png: a map where each pixel holds the number of its thing in PROPS (0: none);
- sea_day.png / sea_night.png: a strip of open water, drawn again and again below the map while you fish (the
  picture's own last rows have the boats' reflections, lily pads, ice and floating lanterns, which would repeat);
- plaza.json: the size, where people can walk (a grid of CELL px), the props, the doors and where people appear.

The usual Plaza goes to web/public/plaza, the Christmas one to web/public/plaza/navidad (web/src/season.js says until
when). Run `python -m core.city.plaza_art` after changing anything here; a test checks the files are up to date.
"""
import base64
import json
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(__file__)
ASSETS = os.path.join(HERE, "assets", "plaza")
WEB = os.path.join(HERE, "..", "..", "web", "public", "plaza")
W, H, CELL = 1024, 576, 8

# ---------------- where you can walk ----------------
# rectangles (x0, y0, x1, y1) and ellipses (cx, cy, rx, ry), in map pixels, added (WALK) then taken out (BLOCK).
WALK = [
    (0, 212, 270, 346),      # the square, in front of the ramen stall's deck
    (270, 204, 764, 346),    # in front of the casa de la suerte and the tea house
    (764, 248, 1024, 346),   # below the temple's terrace
    (852, 236, 916, 248),    # the foot of the temple's stairs
    (78, 200, 114, 212),     # the foot of the tailor's stairs
    (172, 346, 214, 372),    # the three stairs down to the boardwalk
    (497, 346, 547, 372),
    (840, 346, 890, 372),
    (0, 372, 1024, 448),     # the boardwalk
    (298, 448, 342, 546),    # the piers
    (691, 448, 735, 546),
]
BLOCK_COMMON = [
    (104, 224, 122, 242),    # the ramen stall's menu board
    (116, 292, 186, 318),    # the lantern cart
    (322, 248, 384, 322),    # the mine's gate
    (382, 316, 408, 332),    # the mine's sign
    (826, 290, 906, 312),    # the umbrella stall
    (14, 304, 30, 322),      # the lamp on the left lawn
    (992, 304, 1010, 322),   # the lamp on the right lawn
    # the posts of the strings of lanterns, at the top of the boardwalk
    *[(x - 3, 376, x + 4, 388) for x in (10, 120, 260, 400, 620, 760, 940, 1014)],
    # stone lanterns on the boardwalk
    (130, 394, 147, 406), (431, 394, 448, 406), (549, 394, 568, 406), (891, 394, 908, 406),
    # benches
    (56, 390, 101, 402), (178, 426, 222, 438), (338, 390, 382, 402),
    (648, 390, 691, 402), (815, 426, 859, 438), (959, 390, 1001, 402),
]
BLOCK = {
    "plaza": BLOCK_COMMON + [
        ("e", 512, 286, 86, 50),  # the fountain and its flower bed
        (26, 300, 52, 332),       # the willow's trunk
        # the cherry trees' planters and trunks
        (232, 406, 268, 424), (582, 406, 618, 424), (14, 432, 28, 448), (462, 428, 478, 446), (992, 432, 1006, 448),
    ],
    "navidad": BLOCK_COMMON + [
        ("e", 512, 286, 62, 34),  # the Christmas tree on its plinth
        (774, 418, 812, 448),     # the snowman and his present
        (108, 392, 122, 402),     # a present by the bench
        # the pines' trunks
        (244, 410, 256, 424), (594, 410, 606, 424), (14, 432, 28, 448), (462, 428, 478, 446), (992, 432, 1006, 448),
        # the posts of the lamps with wreaths, by the fence
        (194, 486, 208, 498), (511, 486, 525, 498), (853, 486, 867, 498),
    ],
}

# ---------------- what you can walk behind ----------------
# name, box the thing fits in (x0, y0, x1, y1), and its base: the y where it stands. You're drawn behind it while
# your feet are above its base. The pixels that are really the thing (inside the box) are in <name>_adornos.png.
def _posts():
    return [(f"farolillos {x}", (max(0, x - 22), 318, min(W, x + 23), 390), 386)
            for x in (10, 120, 260, 400, 620, 760, 940, 1014)]


PROPS_COMMON = [
    ("carro de farolillos", (112, 248, 190, 320), 316),
    ("boca de la mina", (318, 242, 390, 332), 326),
    ("cartel de la mina", (381, 306, 410, 336), 333),
    ("menú del ramen", (100, 204, 126, 244), 240),
    ("menú del té", (468, 192, 500, 220), 216),
    ("sombrillas", (822, 258, 910, 316), 310),
    ("farol izquierdo", (10, 284, 34, 324), 320),
    ("farol derecho", (988, 284, 1014, 324), 320),
    *_posts(),
    ("linterna 1", (127, 368, 150, 408), 404), ("linterna 2", (428, 368, 451, 408), 404),
    ("linterna 3", (546, 368, 571, 408), 404), ("linterna 4", (888, 368, 911, 408), 404),
    ("banco 1", (53, 382, 104, 404), 401), ("banco 2", (175, 418, 225, 440), 437),
    ("banco 3", (335, 382, 385, 404), 401), ("banco 4", (645, 382, 694, 404), 401),
    ("banco 5", (812, 418, 862, 440), 437), ("banco 6", (956, 382, 1004, 404), 401),
]
PROPS = {
    "plaza": PROPS_COMMON + [
        ("fuente", (466, 184, 558, 284), 288),
        ("sauce", (0, 238, 80, 336), 330),
        ("cerezo 1", (0, 382, 52, 450), 446), ("cerezo 2", (220, 348, 280, 428), 420),
        ("cerezo 3", (440, 382, 500, 450), 444), ("cerezo 4", (570, 348, 630, 428), 420),
        ("cerezo 5", (968, 382, 1024, 450), 446),
    ],
    "navidad": PROPS_COMMON + [
        ("árbol de Navidad", (460, 164, 564, 302), 292),
        ("muñeco de nieve", (770, 404, 814, 450), 448),
        ("regalo", (106, 382, 124, 404), 401),
        ("farola 1", (184, 416, 216, 500), 496), ("farola 2", (502, 416, 532, 500), 496),
        ("farola 3", (844, 416, 876, 500), 496),
        ("pino 1", (0, 382, 52, 450), 446), ("pino 2", (220, 348, 280, 428), 420),
        ("pino 3", (440, 382, 500, 450), 444), ("pino 4", (570, 348, 630, 428), 420),
        ("pino 5", (968, 382, 1024, 450), 446),
    ],
}

DOORS = [
    {"x": 78, "y": 198, "w": 36, "h": 12, "to": "/ciudad/avatar", "label": "Sastrería", "icon": "👘"},
    {"x": 150, "y": 212, "w": 100, "h": 10, "to": "/plaza/ramen", "label": "Puesto de ramen", "icon": "🍜"},
    {"x": 334, "y": 204, "w": 52, "h": 10, "to": "/casino", "label": "Casa de la Suerte", "icon": "🎲"},
    {"x": 572, "y": 204, "w": 60, "h": 10, "to": "/plaza/te", "label": "Casa de té", "icon": "🍵"},
    {"x": 852, "y": 236, "w": 64, "h": 12, "to": "/gacha", "label": "Templo de la Fortuna", "icon": "⛩️"},
    {"x": 334, "y": 322, "w": 36, "h": 12, "to": "/plaza/vias", "label": "Las vías del Sótano", "icon": "🛤️"},
]
SPAWN = [[522, 340], [480, 340], [566, 340], [410, 300], [622, 300], [522, 226]]
FISHING = [[320, 538], [713, 538]]  # the ends of the two piers
# how much of the map the screen shows: about all of it (the picture is drawn at the avatars' scale)…
VIEW = [W, H]
# …seen 1.75 times closer (the owner chose it among four), so on a computer you see what goes on and the camera
# follows you; a phone shows a part, at least as tall as the map
ZOOM = 1.75
VARIANTS = {"plaza": WEB, "navidad": os.path.join(WEB, "navidad")}


def WalkGrid(name: str) -> np.ndarray:
    """Which cells you can walk on: a cell counts when at least half of its pixels are walkable."""
    m = np.zeros((H, W), bool)
    yy, xx = np.mgrid[0:H, 0:W]
    for x0, y0, x1, y1 in WALK:
        m[y0:y1, x0:x1] = True
    for b in BLOCK[name]:
        if b[0] == "e":
            _, cx, cy, rx, ry = b
            m &= ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 > 1
        else:
            x0, y0, x1, y1 = b
            m[y0:y1, x0:x1] = False
    return m.reshape(H // CELL, CELL, W // CELL, CELL).mean((1, 3)) >= 0.5


def Picture(name: str, when: str) -> Image.Image:
    return Image.open(os.path.join(ASSETS, f"{name}_{'dia' if when == 'day' else 'noche'}.png")).convert("RGBA")


def Labels(name: str) -> np.ndarray:
    return np.array(Image.open(os.path.join(ASSETS, f"{name}_adornos.png")))


SEA = 16  # rows of the strip of open water


def Sea(pic: Image.Image) -> Image.Image:
    """The picture's last rows with whatever floats on them painted out: each run of columns with something in it is
    replaced by a run of plain water as wide (water is the few colours that cover most of the strip), the one that
    joins the water on both sides best."""
    a = np.array(pic.convert("RGB"))[H - SEA:H]
    key = (a[..., 0].astype(np.int32) << 16) | (a[..., 1].astype(np.int32) << 8) | a[..., 2]
    cols, counts = np.unique(key, return_counts=True)
    order = np.argsort(-counts)
    water = set(cols[order[:np.searchsorted(np.cumsum(counts[order]) / key.size, 0.85) + 1]].tolist())
    odd = ~np.isin(key, list(water))
    busy = odd.sum(0) >= 2
    busy = np.convolve(busy, np.ones(7), "same") > 0  # and a little around it
    out, x = a.copy(), 0
    while x < W:
        if not busy[x]:
            x += 1
            continue
        x1 = x
        while x1 < W and busy[x1] and x1 - x < 32:  # in pieces, so there is always plain water as wide
            x1 += 1
        w = x1 - x
        # the plain run whose edges look most like the water on both sides of the hole (so no seam shows)
        left, right = out[:, max(0, x - 1)].astype(int), a[:, min(W - 1, x1)].astype(int)
        best, cost = None, None
        for s in range(0, W - w + 1):
            if busy[s:s + w].any():
                continue
            c = np.abs(a[:, s].astype(int) - left).sum() + np.abs(a[:, s + w - 1].astype(int) - right).sum() + abs(s - x) // 8
            if cost is None or c < cost:
                best, cost = s, c
        out[:, x:x1] = a[:, best:best + w]
        x = x1
    return Image.fromarray(out, "RGB")


def Package(name: str):
    """The pictures and the map's data for one version of the Plaza."""
    props, labels = PROPS[name], Labels(name)
    # pack the props on shelves, tallest first
    order = sorted(range(len(props)), key=lambda i: -(props[i][1][3] - props[i][1][1]))
    SW, x, y, shelf, spots = 1024, 0, 0, 0, {}
    for i in order:
        x0, y0, x1, y1 = props[i][1]
        if x + (x1 - x0) > SW:
            x, y, shelf = 0, y + shelf, 0
        spots[i] = (x, y)
        x += x1 - x0 + 1
        shelf = max(shelf, y1 - y0 + 1)
    SH = y + shelf
    sheets = {}
    for when in ("day", "night"):
        pic = Picture(name, when)
        px = np.array(pic)
        sheet = np.zeros((SH, SW, 4), np.uint8)
        for i, (_, (x0, y0, x1, y1), _) in enumerate(props):
            cut = px[y0:y1, x0:x1].copy()
            cut[..., 3] = np.where(labels[y0:y1, x0:x1] == i + 1, 255, 0)
            sx, sy = spots[i]
            sheet[sy:sy + y1 - y0, sx:sx + x1 - x0] = cut
        # the picture itself: it has few colours, so it stays a small palette PNG
        sheets[f"ground_{when}"] = Image.open(os.path.join(ASSETS, f"{name}_{'dia' if when == 'day' else 'noche'}.png"))
        sheets[f"props_{when}"] = Image.fromarray(sheet, "RGBA")
        sheets[f"sea_{when}"] = Sea(pic)
    bits = np.packbits(WalkGrid(name).astype(np.uint8).flatten())
    data = {
        "size": [W, H], "cell": CELL, "cols": W // CELL, "rows": H // CELL,
        "walk": base64.b64encode(bits.tobytes()).decode(),
        "props": [{"sx": spots[i][0], "sy": spots[i][1], "w": b[2] - b[0], "h": b[3] - b[1], "x": b[0], "y": b[1],
                   "base": base, "overlay": False} for i, (_, b, base) in enumerate(props)],
        "doors": DOORS, "spawn": SPAWN, "fishing": FISHING, "sea": True, "view": VIEW, "zoom": ZOOM,
    }
    return sheets, data


def Write():
    for name, out in VARIANTS.items():
        os.makedirs(out, exist_ok=True)
        sheets, data = Package(name)
        for file, im in sheets.items():
            im.save(os.path.join(out, f"{file}.png"), optimize=True)
        with open(os.path.join(out, "plaza.json"), "w") as f:
            json.dump(data, f, separators=(",", ":"), ensure_ascii=False)
        print(f"{name}: {len(data['props'])} props, {len(data['doors'])} doors")


if __name__ == "__main__":
    Write()
