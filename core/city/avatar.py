"""
The avatars: a 2006-2010 pixel base (two bodies with the same silhouette, so every garment fits both), front view,
dressed in layers: body (skin) -> eyes -> shoes -> bottom -> top (or a whole outfit) -> hair.

Body, skin, eyes and hair are free to change. Garments are bought (core/city/wardrobe.py). Every layer is drawn here,
garments like a pixel artist would: their own dark outline, a little volume past the body, light from the top left,
folds and details (collars, zips, cuffs, pockets). Run `python -m core.city.avatar` after changing anything: it draws
every layer into web/public/city/avatar (one atlas, every sprite the same size and anchor, so they stack).
"""

import json
import os
import random

from PIL import Image

HERE = os.path.dirname(__file__)
OUT_DIR = os.path.join(HERE, "..", "..", "web", "public", "city", "avatar")
BASES = {"a": os.path.join(HERE, "assets", "avatar", "base_a.png"), "b": os.path.join(HERE, "assets", "avatar", "base_b.png")}
FRAME = 7  # front, standing
CROP = (14, 6, 50, 62)  # the part of the 64x64 cell every sprite keeps
SIZE = (CROP[2] - CROP[0], CROP[3] - CROP[1])
FEET = (32 - CROP[0], 60 - CROP[1])  # where the avatar stands, inside a sprite

A, B = (87, 46, 29), (119, 67, 46)
OUTLINE = (A, B, (73, 42, 30))
SK = {(215, 139, 100): 0, (250, 210, 169): 1, (255, 235, 198): 2}  # the base's skin: shadow, mid, light
N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))


def mul(c, f):
    return tuple(max(0, min(255, round(v * f))) for v in c)


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def lum(c):
    return 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]


def pal(c):
    """'1' outline, '2' shadow, '3' base, '4' light."""
    return {"1": mix(mul(c, 0.32), (20, 14, 18), 0.35), "2": mul(c, 0.7), "3": c, "4": mix(c, (255, 255, 255), 0.3)}


BODIES = {"a": "Cuerpo A", "b": "Cuerpo B"}
SKINS = {"palida": ("Pálida", (252, 224, 204)), "clara": ("Clara", (246, 200, 160)), "dorada": ("Dorada", (232, 178, 128)),
         "media": ("Media", (214, 156, 110)), "morena": ("Morena", (170, 108, 70)), "oscura": ("Oscura", (110, 68, 46))}
EYES = {"azul": (40, 120, 190), "verde": (60, 140, 80), "marron": (110, 64, 40), "miel": (180, 130, 50),
        "gris": (120, 130, 140), "violeta": (140, 80, 200), "rojo": (200, 50, 60), "rosa": (220, 90, 160)}
HAIR_COLORS = {"negro": (36, 30, 36), "castano-oscuro": (70, 44, 32), "castano": (120, 72, 44), "pelirrojo": (176, 74, 40),
               "rubio": (236, 200, 112), "platino": (240, 232, 206), "blanco": (222, 222, 230), "rojo": (190, 40, 52),
               "rosa": (240, 120, 180), "morado": (130, 80, 200), "azul": (60, 110, 220), "turquesa": (60, 200, 210)}


# ---------------- the base ----------------
_BASES = {}


def Base(body: str) -> dict:
    """{(x, y): color} of the naked base, in 64x64 cell coordinates."""
    if body not in _BASES:
        I = Image.open(BASES[body]).convert("RGBA").crop((64 * FRAME, 0, 64 * FRAME + 64, 64))
        _BASES[body] = {(x, y): I.getpixel((x, y))[:3] for x in range(64) for y in range(64) if I.getpixel((x, y))[3]}
    return _BASES[body]


def EyePixels(P: dict) -> list:
    return [p for p, c in P.items() if 28 <= p[1] <= 32 and c not in SK and c not in OUTLINE]


def body_layer(body, skin):
    P = Base(body)
    S = pal(SKINS[skin][1])
    out = {}
    for p, c in P.items():
        if c in SK:
            out[p] = (S["2"], S["3"], mix(S["3"], (255, 255, 255), 0.18))[SK[c]]
        elif c in OUTLINE:
            out[p] = mix(S["1"], (60, 30, 20), 0.4) if c == A else mix(S["2"], (90, 50, 36), 0.5)
        else:
            out[p] = c
    return out


def eyes_layer(body, eye):
    """The base's own eyes in another color: whites stay, the rest follows its light."""
    P = Base(body)
    E = EYES[eye]
    Px = EyePixels(P)
    L = sorted({lum(P[p]) for p in Px})
    return {p: P[p] if lum(P[p]) > 225 else mix(mul(E, 0.45), mix(E, (255, 255, 255), 0.55), (lum(P[p]) - L[0]) / max(1, L[-1] - L[0]))
            for p in Px}


# ---------------- garments ----------------
def region(P, rows, keep=None, bulk=0, bulk_rows=()):
    R = {p for p in P if rows[0] <= p[1] <= rows[1] and (keep is None or keep(*p))}
    for _ in range(bulk):
        R |= {(x + dx, y) for (x, y) in R for dx in (-1, 1) if y in bulk_rows}
    return R


def shade(R, P):
    """'1' on the silhouette, '2' on the right and along the body's inner lines, '4' on the left."""
    out = {}
    rows = {}
    for x, y in R:
        rows.setdefault(y, []).append(x)
    for (x, y) in R:
        if any((x + dx, y + dy) not in R for dx, dy in N4 if not (dy == -1 and (x, y - 1) in P and (x, y - 1) not in R and y > 36)):
            out[(x, y)] = "1"
        elif P.get((x, y)) in OUTLINE:
            out[(x, y)] = "2"
        else:
            left, right = min(rows[y]), max(rows[y])
            out[(x, y)] = "4" if x <= left + 1 else "2" if x >= right - 2 else "3"
    return out


def put(D, pts, k):
    for p in pts:
        D[p] = k


def cuffs(D, y):
    for x in list(range(22, 28)) + list(range(37, 43)):
        if (x, y) in D:
            D[(x, y)] = "1"
        if (x, y - 1) in D and D[(x, y - 1)] != "1":
            D[(x, y - 1)] = "2"


def top(P, kind):
    sleeve_end = {"camiseta": 42, "tirantes": 0, "camisa": 47, "sudadera": 47, "chaqueta": 47, "tang": 47}[kind]
    bulky = kind in ("sudadera", "chaqueta", "tang")
    R = region(P, (35, 50), lambda x, y: not (x <= 27 or x >= 37) or y < 39 or y <= sleeve_end,
               bulk=1 if bulky else 0, bulk_rows=range(37, 49))
    if kind == "tirantes":
        R = {p for p in R if 27 <= p[0] <= 37 and not (p[1] <= 37 and p[0] not in (28, 29, 35, 36))}
    D = shade(R, P)
    for x in range(25, 40):  # hem
        if (x, 50) in D and D[(x, 50)] != "1":
            D[(x, 50)] = "2"
    if kind == "camiseta":
        put(D, [(30, 35), (34, 35)], "1")
        put(D, [(31, 35), (32, 35), (33, 35)], "2")
        cuffs(D, 42)
    elif kind == "tirantes":
        put(D, [(x, 38) for x in range(30, 35)], "2")
    elif kind == "camisa":
        put(D, [(29, 34), (30, 35), (35, 34), (34, 35)], "w")  # collar points
        put(D, [(31, 35), (33, 35)], "2")
        put(D, [(32, y) for y in range(36, 50)], "2")  # placket
        put(D, [(32, y) for y in (37, 40, 43, 46)], "w")
        put(D, [(29, 40), (30, 40)], "2")  # pocket
        cuffs(D, 47)
    elif kind == "sudadera":
        put(D, [(29, 34), (30, 34), (34, 34), (35, 34), (28, 35), (36, 35)], "1")  # hood
        put(D, [(x, 35) for x in range(29, 36)], "2")
        for y in range(36, 41):
            put(D, [(31, y), (33, y)], "w")  # drawstrings
        put(D, [(x, 45) for x in range(29, 36)] + [(29, 46), (35, 46)], "1")  # pocket
        put(D, [(28, 46), (28, 47), (36, 46), (36, 47)], "2")
        cuffs(D, 47)
    elif kind in ("chaqueta", "tang"):
        put(D, [(29, 33), (30, 33), (34, 33), (35, 33), (28, 34), (29, 34), (30, 34), (34, 34), (35, 34), (36, 34)], "1")  # collar
        put(D, [(29, 35), (30, 35), (34, 35), (35, 35)], "3")
        if kind == "chaqueta":
            put(D, [(32, y) for y in range(35, 51)], "k")  # zip
            put(D, [(32, y) for y in range(36, 50, 3)], "w")
            put(D, [(28, 44), (29, 44), (30, 44), (34, 44), (35, 44), (36, 44)], "1")
        else:  # Chinese jacket: frog buttons across, a band at the collar and the hem
            put(D, [(31, 35), (32, 35), (33, 35)], "w")
            for y in (37, 40, 43, 46):
                put(D, [(31, y), (32, y), (33, y)], "w")
            put(D, [(x, 49) for x in range(26, 39)], "w")
        cuffs(D, 47)
    return D


def baroque(D, rows, xs):
    """A gold scroll on dark cloth (our own motif)."""
    T = ["01000", "10100", "00101", "00010", "00000"]
    for (x, y), k in list(D.items()):
        if k != "1" and rows[0] <= y <= rows[1] and xs[0] <= x <= xs[1] and T[y % 5][x % 5] == "1":
            D[(x, y)] = "w"


def bottom(P, kind):
    if kind in ("falda", "plisada"):
        R = {(x, y) for y in range(49, 54) for x in range(27 - (y - 49) // 2, 38 + (y - 49) // 2)}
        D = shade(R, P)
        for y in range(50, 53):
            for x in ((29, 32, 35) if kind == "falda" else (28, 30, 32, 34, 36)):
                if D.get((x, y)) != "1":
                    D[(x, y)] = "2"
        return D
    end = 53 if kind == "short" else 56
    R = region(P, (49, end), lambda x, y: 26 <= x <= 38, bulk=1, bulk_rows=range(51, end + 1))
    R -= {(32, y) for y in range(51, 61)}  # the gap between the legs
    D = shade(R, P)
    for x in range(26, 39):
        if (x, 50) in D and D[(x, 50)] != "1":
            D[(x, 50)] = "2"  # waistband
    for y in range(51, end + 1):
        for x in (31, 33):
            if D.get((x, y)) != "1":
                D[(x, y)] = "2"
    if kind == "cargo":
        put(D, [(26, 52), (27, 52), (28, 52), (36, 52), (37, 52), (38, 52)], "1")
        put(D, [(26, 53), (28, 53), (36, 53), (38, 53)], "w")
    if kind == "vaquero":
        put(D, [(30, 51), (34, 51)], "w")  # stitching
    if kind == "raya":  # a satin stripe down the side
        put(D, [(26, y) for y in range(51, 57)] + [(38, y) for y in range(51, 57)], "w")
    return D


def shoes(P, kind):
    start = {"zapatillas": 57, "botas": 54, "sandalias": 59, "vestir": 57, "tacones": 57, "led": 57}[kind]
    R = {p for p in P if p[1] >= start}
    if kind == "botas":
        R |= {(x, y) for y in range(54, 57) for x in (26, 38)}
    if kind == "tacones":
        R -= {(x, 60) for x in range(28, 31)} | {(x, 60) for x in range(34, 37)}
    D = shade(R, P)
    for x in range(22, 43):
        if (x, 60) in D:
            D[(x, 60)] = "w" if kind == "led" else "1"
        if (x, 59) in D and D[(x, 59)] != "1":
            D[(x, 59)] = "w" if kind in ("zapatillas",) else "4" if kind == "vestir" else "2"
    if kind == "sandalias":
        D.update({(x, 58): "1" for x in (26, 28, 30, 34, 36, 38)})
    return D


def dress(P):
    """A long dress: straps, a fitted bodice and a flared skirt."""
    R = {(x, y) for y in range(38, 45) for x in range(27, 38) if (x, y) in P}
    R |= {(x, y) for y in range(45, 58) for x in range(27 - (y - 45) // 3, 38 + (y - 45) // 3)}
    R |= {(x, y) for y in range(35, 38) for x in (28, 29, 35, 36)}
    D = shade(R, P)
    put(D, [(x, 38) for x in range(28, 37)], "w")  # gold neckline
    put(D, [(x, 45) for x in range(27, 38)], "w")  # waist
    baroque(D, (46, 56), (23, 41))
    put(D, [(x, 57) for x in range(22, 43) if (x, 57) in D], "w")  # gold hem
    return D


def tuxedo(P):
    """Jacket with satin lapels over a white shirt and a bow tie; trousers with a satin stripe."""
    D = top(P, "chaqueta")
    for y in range(34, 43):
        w = max(0, (42 - y) // 2)
        put(D, [(x, y) for x in range(32 - w, 33 + w)], "s")  # the shirt in the V
        put(D, [(32 - w - 1, y), (33 + w, y), (32 - w - 2, y), (34 + w, y)], "4")  # satin lapels
    put(D, [(30, 36), (31, 36), (33, 36), (34, 36), (30, 37), (34, 37)], "k")  # bow tie
    put(D, [(32, 36)], "1")
    put(D, [(32, y) for y in range(42, 51)], "1")
    put(D, [(31, 44), (31, 47)], "w")  # gold buttons
    D.update(bottom(P, "raya"))
    return D


# id: (name, slot, price, line, drawing, colors)
#   slot: top | bottom | shoes | outfit (an outfit replaces top, bottom and shoes)
#   line: inicial (the free starter clothes, not sold) | basico | lujo | vibe (boosters only)
#   colors: {"3": cloth, "w": details, "k": dark details, "s": shirt}
ITEMS = {
    # the free starter clothes (one of each, in a random color, for everyone)
    **{f"camiseta-basica-{n}": ("Camiseta básica", "top", 0, "inicial", "camiseta", {"3": c, "w": (240, 240, 240)})
       for n, c in {"gris": (140, 144, 150), "azul": (70, 110, 180), "verde": (80, 140, 90), "roja": (180, 64, 60)}.items()},
    **{f"pantalon-basico-{n}": ("Pantalón básico", "bottom", 0, "inicial", "pantalon", {"3": c})
       for n, c in {"azul": (54, 66, 104), "gris": (80, 84, 92), "negro": (40, 40, 48)}.items()},
    "zapatillas-basicas": ("Zapatillas básicas", "shoes", 0, "inicial", "zapatillas", {"3": (90, 94, 104), "w": (230, 230, 230)}),
    # tops
    "camiseta-blanca": ("Camiseta blanca", "top", 1000, "basico", "camiseta", {"3": (240, 240, 234)}),
    "camiseta-negra": ("Camiseta negra", "top", 1000, "basico", "camiseta", {"3": (44, 44, 52)}),
    "camiseta-amarilla": ("Camiseta amarilla", "top", 1200, "basico", "camiseta", {"3": (240, 196, 80)}),
    "tirantes": ("Camiseta de tirantes", "top", 1000, "basico", "tirantes", {"3": (236, 236, 230)}),
    "camisa-blanca": ("Camisa blanca", "top", 2500, "basico", "camisa", {"3": (236, 238, 242), "w": (250, 250, 252)}),
    "camisa-azul": ("Camisa azul", "top", 2500, "basico", "camisa", {"3": (130, 170, 220), "w": (236, 240, 248)}),
    "sudadera-gris": ("Sudadera gris", "top", 2000, "basico", "sudadera", {"3": (150, 152, 158), "w": (236, 236, 236)}),
    "sudadera-verde": ("Sudadera verde", "top", 2200, "basico", "sudadera", {"3": (70, 160, 124), "w": (236, 236, 236)}),
    "sudadera-morada": ("Sudadera morada", "top", 2200, "basico", "sudadera", {"3": (146, 90, 220), "w": (236, 236, 236)}),
    "chaqueta-militar": ("Chaqueta militar", "top", 3500, "basico", "chaqueta", {"3": (98, 116, 92), "w": (230, 230, 230), "k": (40, 46, 40)}),
    "chaqueta-negra": ("Chaqueta negra", "top", 3500, "basico", "chaqueta", {"3": (44, 44, 54), "w": (200, 200, 210), "k": (20, 20, 24)}),
    "chaqueta-tang": ("Chaqueta Tang", "top", 5000, "basico", "tang", {"3": (170, 30, 40), "w": (232, 186, 70)}),
    # bottoms
    "vaqueros": ("Vaqueros", "bottom", 1500, "basico", "vaquero", {"3": (60, 90, 150), "w": (220, 170, 80)}),
    "pantalon-negro": ("Pantalón negro", "bottom", 1500, "basico", "pantalon", {"3": (36, 36, 44)}),
    "chinos": ("Chinos", "bottom", 1800, "basico", "pantalon", {"3": (196, 180, 140)}),
    "cargo": ("Pantalón cargo", "bottom", 2500, "basico", "cargo", {"3": (90, 96, 74), "w": (60, 64, 50)}),
    "short-vaquero": ("Short vaquero", "bottom", 1000, "basico", "short", {"3": (90, 130, 190)}),
    "falda-negra": ("Falda negra", "bottom", 1500, "basico", "falda", {"3": (44, 44, 56)}),
    "falda-plisada": ("Falda plisada", "bottom", 2000, "basico", "plisada", {"3": (170, 40, 50)}),
    # shoes: 500 each
    "zapatillas-blancas": ("Zapatillas blancas", "shoes", 500, "basico", "zapatillas", {"3": (236, 236, 236), "w": (255, 255, 255)}),
    "zapatillas-negras": ("Zapatillas negras", "shoes", 500, "basico", "zapatillas", {"3": (40, 40, 46), "w": (236, 236, 236)}),
    "botas-marrones": ("Botas marrones", "shoes", 500, "basico", "botas", {"3": (110, 70, 44)}),
    "botas-negras": ("Botas negras", "shoes", 500, "basico", "botas", {"3": (36, 34, 38)}),
    "sandalias": ("Sandalias", "shoes", 500, "basico", "sandalias", {"3": (130, 86, 54)}),
    "zapatos-vestir": ("Zapatos de vestir", "shoes", 500, "basico", "vestir", {"3": (30, 28, 32)}),
    # the luxury line: a whole outfit, 10.000 (our own baroque gold, no brand)
    "vestido-barroco": ("Vestido Barroco", "outfit", 10000, "lujo", "vestido", {"3": (26, 22, 30), "w": (232, 186, 70)}),
    "vestido-imperial": ("Vestido Imperial", "outfit", 10000, "lujo", "vestido", {"3": (150, 20, 36), "w": (240, 200, 90)}),
    "smoking-noir": ("Smoking Noir", "outfit", 10000, "lujo", "smoking", {"3": (24, 24, 30), "w": (232, 186, 70), "k": (16, 16, 20), "s": (246, 246, 244)}),
    "smoking-blanco": ("Smoking Blanco", "outfit", 10000, "lujo", "smoking", {"3": (236, 234, 228), "w": (232, 186, 70), "k": (24, 24, 30), "s": (250, 250, 250)}),
    # Vibe: for boosters only
    "chaqueta-vibe": ("Chaqueta Vibe", "top", 3000, "vibe", "chaqueta", {"3": (30, 26, 44), "w": (40, 240, 255), "k": (255, 50, 200)}),
    "sudadera-vibe": ("Sudadera Vibe", "top", 3000, "vibe", "sudadera", {"3": (120, 50, 200), "w": (40, 240, 255)}),
    "cargo-vibe": ("Cargo Vibe", "bottom", 3000, "vibe", "cargo", {"3": (28, 26, 36), "w": (255, 50, 200)}),
    "zapatillas-led": ("Zapatillas LED", "shoes", 500, "vibe", "led", {"3": (34, 30, 46), "w": (40, 240, 255)}),
}
LINES = {"basico": "Básicos", "lujo": "Lujo", "vibe": "Vibe (boosters)"}
SLOTS = ("top", "bottom", "shoes", "outfit")


def garment(item: str, body: str) -> dict:
    """{(x, y): color} of a garment on a body."""
    _, slot, _, _, kind, colors = ITEMS[item]
    P = Base(body)
    if kind == "vestido":
        D, D2 = dress(P), shoes(P, "tacones")
    elif kind == "smoking":
        D, D2 = tuxedo(P), shoes(P, "vestir")
    elif slot == "top":
        D, D2 = top(P, kind), {}
    elif slot == "bottom":
        D, D2 = bottom(P, kind), {}
    else:
        D, D2 = shoes(P, kind), {}
    C = pal(colors["3"])
    Extra = {"w": colors.get("w", (236, 236, 236)), "k": colors.get("k", mul(colors["3"], 0.45)), "s": colors.get("s", (246, 246, 244))}
    out = {}
    if D2:  # an outfit's own shoes, in its detail color for the heels and black for the rest
        S = pal(colors["w"] if kind == "vestido" else (24, 24, 28))
        out.update({p: S[k] if k in S else Extra.get(k, S["3"]) for p, k in D2.items()})
    out.update({p: C[k] if k in C else Extra[k] for p, k in D.items()})
    if kind == "led":  # the soles glow
        out.update({p: colors["w"] for p, k in D.items() if k == "w"})
    return out


# ---------------- hair ----------------
# Drawn row by row: {y: [(from x, to x), ...]}. The head spans x 26-38 (25-39 at the cheeks), its top is y 21, the
# eyebrows y 28 and the eyes x 29-31 / 33-35 on y 29-32: below y 28 hair only goes at the sides or between the eyes.
TOP = {17: [(29, 35)], 18: [(27, 37)], 19: [(26, 38)], 20: [(25, 39)], 21: [(25, 39)], **{y: [(24, 40)] for y in range(22, 27)}}
FRINGE = {27: [(24, 29), (31, 34), (36, 40)], 28: [(24, 28), (32, 33), (37, 40)], 29: [(24, 27), (38, 40)], 30: [(24, 26), (39, 40)]}
HAIR = {
    "corto": ("Corto", {**TOP, **FRINGE}),
    "despeinado": ("Despeinado", {13: [(30, 30), (36, 36)], 14: [(22, 22), (30, 31), (35, 36)], 15: [(22, 24), (29, 32), (34, 37), (42, 42)],
                                  16: [(23, 25), (28, 38), (41, 42)], **TOP, 17: [(23, 41)], 18: [(24, 40)],
                                  27: [(23, 29), (31, 34), (36, 41)], 28: [(23, 28), (32, 33), (37, 41)], 29: [(23, 27), (38, 42)],
                                  30: [(22, 26), (39, 42)], 31: [(23, 25), (39, 41)], 32: [(24, 25), (40, 41)]}),
    "largo": ("Largo", {**TOP, **FRINGE, **{y: [(23, 27), (37, 41)] for y in range(29, 44)}, 44: [(24, 27), (37, 40)], 45: [(25, 26), (38, 39)]}),
    "melena": ("Melena", {**TOP, **FRINGE, **{y: [(23, 27), (37, 41)] for y in range(29, 36)}, 36: [(24, 26), (38, 40)]}),
    "coletas": ("Coletas", {**TOP, **FRINGE, 21: [(20, 22), (25, 39), (42, 44)], 22: [(19, 44)],
                            **{y: [(18, 22), (24, 40), (42, 46)] for y in range(23, 27)},
                            27: [(18, 29), (31, 34), (36, 46)], 28: [(18, 28), (32, 33), (37, 46)],
                            **{y: [(18, 22), (24, 26), (38, 40), (42, 46)] for y in (29, 30)},
                            **{y: [(18, 22), (42, 46)] for y in range(31, 36)}, 36: [(19, 21), (43, 45)], 37: [(19, 21), (43, 45)],
                            38: [(20, 20), (44, 44)]}),
    "mono": ("Moño", {**TOP, **FRINGE, 11: [(30, 34)], 12: [(29, 35)], 13: [(28, 36)], 14: [(28, 36)], 15: [(29, 35)], 16: [(30, 34)]}),
    "afro": ("Afro", {12: [(28, 36)], 13: [(25, 39)], 14: [(23, 41)], 15: [(22, 42)], 16: [(21, 43)], **{y: [(20, 44)] for y in range(17, 27)},
                      27: [(20, 29), (31, 34), (36, 44)], 28: [(20, 27), (37, 44)], 29: [(20, 26), (38, 44)], 30: [(21, 25), (39, 43)],
                      31: [(22, 24), (40, 42)]}),
    "rapado": ("Rapado", {18: [(29, 35)], 19: [(27, 37)], 20: [(26, 38)], 21: [(26, 38)], **{y: [(25, 39)] for y in range(22, 25)},
                          25: [(25, 27), (37, 39)]}),
}
PARTS = [(31, 22), (31, 23), (30, 24), (30, 25), (30, 26), (35, 21), (35, 22), (35, 23), (36, 24), (36, 25), (36, 26)]


def hair_layer(style, color):
    H = {(x, y) for y, segs in HAIR[style][1].items() for a, b in segs for x in range(a, b + 1)}
    C = pal(HAIR_COLORS[color])
    out = {}
    for (x, y) in H:
        if any((x + dx, y + dy) not in H for dx, dy in N4):
            out[(x, y)] = C["1"]
            continue
        row = [xx for xx, yy in H if yy == y]
        left, right = min(row), max(row)
        if y >= 27 or x >= right - 2:
            out[(x, y)] = C["2"]
        elif (x <= left + 3 and y <= 25) or (y == 19 and x < 33) or (y == 20 and 27 <= x <= 30):
            out[(x, y)] = C["4"]
        else:
            out[(x, y)] = C["3"]
    for p in PARTS:  # where locks part
        if p in out and out[p] != C["1"]:
            out[p] = C["2"]
    return out


# ---------------- a whole avatar ----------------
def Layers(look: dict) -> list[str]:
    """The atlas sprites of a look, bottom to top."""
    b = look["body"]
    L = [f"body:{b}:{look['skin']}", f"eyes:{b}:{look['eyes']}"]
    if look.get("outfit"):
        L.append(f"item:{look['outfit']}:{b}")
    else:
        L += [f"item:{look[s]}:{b}" for s in ("shoes", "bottom", "top") if look.get(s)]
    return L + [f"hair:{look['hair']}:{look['hair_color']}"]


def Sprite(name: str) -> dict:
    kind, a, b = name.split(":")
    if kind == "body":
        return body_layer(a, b)
    if kind == "eyes":
        return eyes_layer(a, b)
    if kind == "hair":
        return hair_layer(a, b)
    return garment(a, b)


def Image_(pixels: dict) -> Image.Image:
    I = Image.new("RGBA", (64, 64))
    for (x, y), c in pixels.items():
        if 0 <= x < 64 and 0 <= y < 64:
            I.putpixel((x, y), (*c, 255))
    return I.crop(CROP)


def Draw(look: dict) -> Image.Image:
    """A look as one image (SIZE, standing at FEET)."""
    Out = Image.new("RGBA", SIZE)
    for name in Layers(look):
        Out.alpha_composite(Image_(Sprite(name)))
    return Out


def Starter(rnd: random.Random | None = None) -> dict:
    """A random free look for someone new."""
    r = rnd or random.Random()
    return {"body": r.choice(list(BODIES)), "skin": r.choice(list(SKINS)), "eyes": r.choice(list(EYES)),
            "hair": r.choice(list(HAIR)), "hair_color": r.choice(list(HAIR_COLORS)[:7]),
            "top": r.choice([I for I in ITEMS if I.startswith("camiseta-basica")]),
            "bottom": r.choice([I for I in ITEMS if I.startswith("pantalon-basico")]),
            "shoes": "zapatillas-basicas", "outfit": None}


def Names() -> list[str]:
    N = [f"body:{b}:{s}" for b in BODIES for s in SKINS] + [f"eyes:{b}:{e}" for b in BODIES for e in EYES]
    N += [f"hair:{h}:{c}" for h in HAIR for c in HAIR_COLORS]
    return N + [f"item:{i}:{b}" for i in ITEMS for b in BODIES]


def Build(out_dir: str = OUT_DIR) -> int:
    """Every layer into one sheet: {"size": [w, h], "feet": [x, y], "sprites": {name: [x, y]}}."""
    os.makedirs(out_dir, exist_ok=True)
    N = Names()
    Cols = 24
    Sheet = Image.new("RGBA", (Cols * SIZE[0], -(-len(N) // Cols) * SIZE[1]))
    Map = {}
    for i, name in enumerate(N):
        x, y = (i % Cols) * SIZE[0], (i // Cols) * SIZE[1]
        Sheet.alpha_composite(Image_(Sprite(name)), (x, y))
        Map[name] = [x, y]
    Sheet.save(os.path.join(out_dir, "sheet.png"), optimize=True)
    with open(os.path.join(out_dir, "atlas.json"), "w") as f:
        json.dump({"size": list(SIZE), "feet": list(FEET), "sprites": Map}, f, separators=(",", ":"))
    return len(N)


if __name__ == "__main__":
    print(Build(), "sprites ->", os.path.abspath(OUT_DIR))
