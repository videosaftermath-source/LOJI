"""
The avatars: front view, on TheRealFusion's base (a boy, "a", and a girl, "b"; given to LOJI by its author), dressed
in layers: body (skin and underwear) -> eyes -> shoes -> bottom -> top (or a whole outfit) -> face -> hair -> head.

Body, skin, eyes and hair are free to change. Garments are bought (core/city/wardrobe.py). Garments are drawn here on
the base: cloth takes the body's own light and shadow (so it has volume where the body has it), a pixel of bulk where
it's thick, its own outline, and its details (collars, zips, cuffs, stripes, prints). Run `python -m core.city.avatar`
after changing anything: it draws every layer into web/public/city/avatar (one atlas, every sprite the same size and
the same feet, so they stack).
"""

import hashlib
import json
import os
import random

from PIL import Image

HERE = os.path.dirname(__file__)
OUT_DIR = os.path.join(HERE, "..", "..", "web", "public", "city", "avatar")
BASES = {b: os.path.join(HERE, "assets", "avatar", f"fusion_{b}.png") for b in ("a", "b", "c")}
PAD = 9  # room above the head for tall hair (an afro, a bun, a crest): drawing coordinates start PAD rows down
SIZE = (48, 74 + PAD)
FEET = (24, 72 + PAD)  # where the avatar stands, inside a sprite
NECK = 26 + PAD  # where clothes start (the shop crops its cards here)
C = 23  # the middle column (the base is drawn around x 23)
N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))

# The base's own colors: skin from light to its brown line, then black lines and the eyes
SKIN_TONES = {(251, 220, 200): 0, (249, 193, 157): 1, (234, 151, 119): 2, (179, 103, 57): 3, (130, 65, 27): 4,
              (173, 109, 125): 5, (118, 76, 58): 6}  # 5: lips, 6: brows
EYE_TONES = {(114, 179, 251): 0, (19, 128, 248): 1, (31, 73, 93): 2}
WHITE = (255, 255, 255)


def mul(c, f):
    return tuple(max(0, min(255, round(v * f))) for v in c)


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def lum(c):
    return 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]


def pal(c):
    """'1' outline, '2' shadow, '3' base, '4' light."""
    return {"1": mix(mul(c, 0.3), (20, 14, 18), 0.35), "2": mul(c, 0.72), "3": c, "4": mix(c, (255, 255, 255), 0.28)}


def near(c, table):
    """The base color c is closest to (the base has a few near-duplicates)."""
    k = min(table, key=lambda t: sum((a - b) ** 2 for a, b in zip(t, c)))
    return k if sum((a - b) ** 2 for a, b in zip(k, c)) < 60 else None


BODIES = {"a": "Cuerpo A", "b": "Cuerpo B", "c": "Cuerpo C"}
PUBLIC_BODIES = ("a", "b")  # body C (B's face and belly on A's body, a little eyeliner) is in EXCLUSIVE
SKINS = {"palida": ("Pálida", (252, 224, 204)), "clara": ("Clara", (246, 200, 160)), "dorada": ("Dorada", (232, 178, 128)),
         "media": ("Media", (214, 156, 110)), "morena": ("Morena", (170, 108, 70)), "oscura": ("Oscura", (110, 68, 46))}
EYES = {"azul": (40, 120, 190), "verde": (60, 140, 80), "marron": (110, 64, 40), "miel": (180, 130, 50),
        "gris": (120, 130, 140), "violeta": (140, 80, 200), "rojo": (200, 50, 60), "rosa": (220, 90, 160)}
HAIR_COLORS = {"negro": (36, 30, 36), "castano-oscuro": (70, 44, 32), "castano": (120, 72, 44), "pelirrojo": (176, 74, 40),
               "rubio": (236, 200, 112), "platino": (240, 232, 206), "blanco": (222, 222, 230), "rojo": (190, 40, 52),
               "rosa": (240, 120, 180), "morado": (130, 80, 200), "azul": (60, 110, 220), "turquesa": (60, 200, 210),
               "cobrizo": (132, 50, 46), "negro-mechas": (34, 30, 40)}
# colors with light streaks through them (hair_layer paints them on the strands)
STREAKS = {"negro-mechas": (196, 200, 214)}
# little hair ties, in small-head coordinates, for the styles that have them
TIES = {"trenzas": ((150, 96, 214), [(23, 32), (40, 32), (22, 45), (42, 45)])}
# styles whose braids fall behind the body: they show beside the neck and the shoulders, not over the clothes
BEHIND = {"trenzas"}


# ---------------- the base ----------------
_BASES = {}


def Base(body: str) -> dict:
    """{(x, y): color} of the base in underwear-less skin, SIZE coordinates."""
    if body not in _BASES:
        I = Image.open(BASES[body]).convert("RGBA")
        _BASES[body] = {(x, y): I.getpixel((x, y))[:3] for x in range(I.width) for y in range(I.height) if I.getpixel((x, y))[3]}
    return _BASES[body]


def tone(c):
    """What a base pixel is: ('skin', 0-6) / ('eye', 0-2) / ('white', 0) / ('line', 0)."""
    k = near(c, SKIN_TONES)
    if k:
        return "skin", SKIN_TONES[k]
    k = near(c, EYE_TONES)
    if k:
        return "eye", EYE_TONES[k]
    if min(c) > 240:
        return "white", 0
    return "line", 0


def Shape(body: str):
    """Where the arms are on this base: the last column of the left arm and the first of the right one."""
    P = Base(body)
    xs = sorted(x for (x, y) in P if y == 39)
    runs, start = [], xs[0]
    for a, b in zip(xs, xs[1:] + [99]):
        if b != a + 1:
            runs.append((start, a))
            start = b
    return runs[0][1], runs[-1][0]


def skin_ramp(skin):
    S = SKINS[skin][1]
    return [mix(S, (255, 255, 255), 0.16), S, mul(S, 0.88), mul(S, 0.74), mix(mul(S, 0.5), (60, 24, 10), 0.35),
            mix(mul(S, 0.8), (200, 90, 110), 0.45), mix(mul(S, 0.45), (60, 30, 20), 0.5)]


# underwear: always on, under everything (a boxer for the boy; bra and panties for the girl)
UNDER = {"a": (54, 60, 78), "b": (236, 226, 232), "c": (54, 60, 78)}


def underwear(body) -> set:
    P = Base(body)
    if body in ("a", "c"):  # C has A's body below the neck
        U = {(x, y) for (x, y) in P if 47 <= y <= 56 and (15 <= x <= 31 or y >= 50)}  # the hands rest at the hips until y 49
    else:
        V = {47: 7, 48: 7, 49: 6, 50: 5, 51: 3, 52: 1}
        U = {(x, y) for (x, y) in P if y in V and abs(x - C) <= V[y]}
        U |= {(x, y) for (x, y) in P if 31 <= y <= 36 and 17 <= x <= 29}  # bra
        U |= {(19, y) for y in range(27, 31)} | {(27, y) for y in range(27, 31)}  # straps
        U = {p for p in U if p in P}
    return U


def body_layer(body, skin):
    P = Base(body)
    S = skin_ramp(skin)
    U = underwear(body)
    Uc = pal(UNDER[body])
    out = {}
    edge = lambda q: any((q[0] + dx, q[1] + dy) not in P for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    for p, c in P.items():
        kind, i = tone(c)
        x, y = p
        if p in U and kind in ("skin", "line"):
            # flat cloth: none of the base's drawing shows through, only the outline at the edge
            left = (x - 1, y) not in U or edge((x - 1, y))
            out[p] = Uc["1"] if kind == "line" or edge(p) else (Uc["4"] if left else Uc["3"]) if body == "b" else (Uc["3"] if left else Uc["2"])
        elif kind == "skin":
            if 28 <= y <= 37 and 17 <= x <= 31 and not edge(p):
                i = min(i, 2)  # a smooth chest: at this size the base's dark marks read as nipples
            out[p] = S[i]
        else:
            out[p] = c
    if body in ("a", "c"):  # the waistband
        for x in range(15, 32):
            if (x, 47) in out and tone(P[(x, 47)])[0] == "skin":
                out[(x, 47)] = mix(Uc["3"], (255, 255, 255), 0.55)
    else:
        for x in range(17, 30):  # lace on top of the bra
            if (x, 31) in out and tone(P[(x, 31)])[0] == "skin":
                out[(x, 31)] = Uc["4"]
    return out


def eyes_layer(body, eye):
    """The base's own eyes in another color: the shine stays white."""
    P = Base(body)
    E = EYES[eye]
    ramp = [mix(E, (255, 255, 255), 0.45), E, mix(mul(E, 0.4), (10, 10, 30), 0.3)]
    return {p: ramp[tone(c)[1]] for p, c in P.items() if tone(c)[0] == "eye"}


# ---------------- garments ----------------
def cloth(P, keep, bulk=0, arms=None):
    """{(x, y): '1'..'4'} of cloth over the body where keep(x, y): the body's light and shadow become the cloth's, its
    outline stays an outline; bulk adds pixels past the sides (never into the gaps between the arms and the body)."""
    R = {p for p in P if keep(*p)}
    L_, R_ = arms or (16, 30)  # the torso between the arms (their lines are at x 16 and 30)
    for _ in range(bulk):
        R |= {(x + d, y) for (x, y) in R for d in (-1, 1)
              if (x + d, y) not in P and keep(x, y) and (x + 2 * d, y) not in R and (x + 2 * d, y) not in P}
    D = {}
    rows = {}
    for x, y in R:
        rows.setdefault(y, []).append(x)
    for (x, y) in R:
        edge = any((x + dx, y + dy) not in R for dx, dy in N4 if not (dy == -1 and (x, y - 1) in P))
        c = P.get((x, y))
        if c is None or edge and (x + 1, y) not in R and (x - 1, y) not in R:
            D[(x, y)] = "1"
            continue
        kind, i = tone(c)
        inside = all((x + dx, y + dy) in P for dx, dy in N4)
        if inside and 27 <= y <= 40 and L_ < x < R_ and kind in ("skin", "line"):
            # the chest: flat cloth, none of the body's shading (muscles, bust) shows through
            D[(x, y)] = "4" if (x - 1, y) not in R else "3"
            continue
        if kind == "line" or kind == "skin" and i == 4:
            # the body's silhouette stays the cloth's outline; its inner lines (muscles) become soft folds
            D[(x, y)] = "2" if inside and kind == "skin" else "1" if not inside or y > 60 else "2"
        elif (x - 1, y) not in R or (x - 1, y) in R and P.get((x - 1, y)) and tone(P[(x - 1, y)])[0] == "line" and x < C:
            D[(x, y)] = "4"
        elif kind == "skin" and i == 3:
            D[(x, y)] = "2"
        elif kind == "skin" and i == 0 and x < C:
            D[(x, y)] = "4"
        else:
            D[(x, y)] = "3"
    for (x, y) in R:  # bulk pixels: the cloth's own outline
        if (x, y) not in P:
            D[(x, y)] = "1"
    return D


def put(D, pts, k):
    for p in pts:
        if p in D:
            D[p] = k


def row(D, y, k, x0=0, x1=47, skip=("1",)):
    for x in range(x0, x1 + 1):
        if (x, y) in D and D[(x, y)] not in skip:
            D[(x, y)] = k


def col(D, x, k, y0, y1, skip=("1",)):
    for y in range(y0, y1 + 1):
        if (x, y) in D and D[(x, y)] not in skip:
            D[(x, y)] = k


def top(body, kind):
    P = Base(body)
    L, R = Shape(body)
    arm = lambda x: x <= L or x >= R
    sleeve = {"camiseta": 34, "tirantes": 0, "camisa": 44, "sudadera": 44, "chaqueta": 44, "tang": 44, "plumifero": 44,
              "crop": 44, "deportiva": 44, "tech": 44, "capa": 38, "tunica": 44, "acolchada": 44, "abierta": 44,
              "tech-crop": 44, "cuello-alto": 44}[kind]
    hem = {"crop": 39, "tech-crop": 40, "tunica": 52, "capa": 46}.get(kind, 48)
    bulky = kind in ("sudadera", "chaqueta", "tang", "plumifero", "acolchada", "abierta", "capa")
    collar = 25 if kind in ("cuello-alto", "sudadera", "tang", "chaqueta", "tech", "plumifero") else 26
    keep = lambda x, y: collar <= y <= hem and (not arm(x) or y <= sleeve) and not (y == 25 and abs(x - C) > 4)
    if kind == "tirantes":
        keep = lambda x, y: 29 <= y <= hem and L + 2 <= x <= R - 2 and not (y <= 31 and L + 4 <= x <= R - 4)
    if kind == "capa":  # a short cape-jacket: wide over the shoulders, open arms below it
        keep = lambda x, y: 26 <= y <= hem and (not arm(x) or y <= sleeve) or 26 <= y <= 38 and L - 2 <= x <= R + 2
    D = cloth(P, keep, bulk=1 if bulky else 0)
    if kind == "capa":
        D.update({(x, y): "1" if y == 38 or x in (L - 2, R + 2) else "3" for y in range(28, 39) for x in (L - 2, L - 1, R + 1, R + 2)
                  if (x, y) not in D})
    row(D, hem, "2")
    cuff = sleeve if sleeve >= 40 else None
    if cuff:
        for x in list(range(0, L + 1)) + list(range(R, 48)):
            if (x, cuff) in D:
                D[(x, cuff)] = "1"
    if kind == "camiseta":
        put(D, [(C - 2, 26), (C + 2, 26)], "1"); put(D, [(C - 1, 26), (C, 26), (C + 1, 26)], "2")
        row(D, 34, "1", 0, L); row(D, 34, "1", R, 47)
    elif kind == "tirantes":
        put(D, [(x, 32) for x in range(C - 3, C + 4)], "2")
    elif kind == "camisa":
        put(D, [(C - 3, 26), (C - 2, 27), (C + 3, 26), (C + 2, 27)], "w"); put(D, [(C - 1, 26), (C + 1, 26)], "2")
        col(D, C, "2", 27, hem - 1)
        put(D, [(C, y) for y in (29, 33, 37, 41, 45)], "w")
        put(D, [(C - 5, 31), (C - 4, 31), (C - 3, 31)], "2")  # pocket
    elif kind == "sudadera":
        for x in range(C - 5, C + 6):
            put(D, [(x, 25)], "1")
        put(D, [(C - 6, 26), (C + 6, 26)], "1"); row(D, 26, "2", C - 5, C + 5)
        col(D, C - 2, "w", 27, 32); col(D, C + 2, "w", 27, 32)  # drawstrings
        row(D, 41, "1", C - 5, C + 5); col(D, C - 5, "1", 41, 46); col(D, C + 5, "1", 41, 46)  # pocket
    elif kind in ("chaqueta", "tang", "tech", "plumifero", "acolchada"):
        row(D, 25, "1", C - 5, C + 5); row(D, 26, "3", C - 5, C + 5)
        put(D, [(C - 5, 26), (C + 5, 26)], "1")
        if kind == "chaqueta":
            col(D, C, "k", 27, hem)
            put(D, [(C, y) for y in range(28, hem, 3)], "w")
            row(D, 41, "1", L + 3, C - 3); row(D, 41, "1", C + 3, R - 3)
        elif kind == "tang":  # Chinese jacket: a standing collar edged in gold, frog buttons, gold hem
            row(D, 27, "w", C - 4, C + 4, skip=())
            col(D, C, "1", 27, hem - 1)
            for y in (29, 32, 35, 38, 41, 44):
                put(D, [(C - 1, y), (C, y), (C + 1, y)], "w")
            row(D, hem, "w", 0, 47)
            row(D, cuff, "w", 0, L, skip=()); row(D, cuff, "w", R, 47, skip=())
        elif kind == "tech":  # neon lines down the front and the arms
            col(D, C, "k", 27, hem)
            for x in (C - 4, C + 4):
                col(D, x, "w", 28, 40)
            row(D, 40, "w", C - 7, C - 4); row(D, 40, "w", C + 4, C + 7)
            col(D, L - 2, "w", 30, 42); col(D, R + 2, "w", 30, 42)
        elif kind == "plumifero":  # quilted: a stitched line every four rows, white piping
            for y in range(29, hem, 4):
                row(D, y, "2")
            col(D, C, "w", 26, hem)
            row(D, 26, "w", C - 4, C + 4)
        else:  # acolchada: two colors in panels, padded shoulders
            col(D, C, "1", 27, hem)
            for y in range(27, hem + 1):
                for x in range(0, 48):
                    if (x, y) in D and D[(x, y)] != "1" and (abs(x - C) <= 3 and y > 33 or arm(x) and y > 36):
                        D[(x, y)] = "k"
            row(D, 33, "1", C - 8, C + 8)
    elif kind == "crop":  # a cropped jacket over a dark top: belly band of the top shows, open front
        for y in range(26, hem + 1):
            put(D, [(x, y) for x in range(C - 2, C + 3)], "k")
        put(D, [(C - 3, y) for y in range(26, hem + 1)], "1"); put(D, [(C + 3, y) for y in range(26, hem + 1)], "1")
        row(D, 26, "w", C - 6, C - 4); row(D, 26, "w", C + 4, C + 6)
    elif kind == "deportiva":  # a sporty jersey: color blocks on the shoulders and sides
        for (x, y) in list(D):
            if D[(x, y)] != "1" and (y <= 29 or arm(x) and y >= 38 or abs(x - C) >= 6 and y >= 40):
                D[(x, y)] = "k"
        row(D, 26, "k", C - 3, C + 3)
    elif kind == "capa":
        for (x, y) in list(D):
            if D[(x, y)] != "1" and y in (30, 34) and (x <= L or x >= R):
                D[(x, y)] = "w"
        col(D, C, "1", 27, hem)
        put(D, [(C - 1, 29), (C + 1, 29), (C, 30)], "w")
        row(D, hem, "w")
    elif kind == "tunica":  # long tunic with a gold V-neck and a belt
        for y in range(26, 32):
            w = max(0, 31 - y) // 2
            put(D, [(x, y) for x in range(C - w, C + w + 1)], "s")
            put(D, [(C - w - 1, y), (C + w + 1, y)], "w")
        row(D, 44, "k", L + 1, R - 1)
        put(D, [(C, 44)], "w")
    elif kind == "abierta":  # an open jacket over a shirt in another color
        for y in range(26, hem + 1):
            put(D, [(x, y) for x in range(C - 3, C + 4)], "k")
        col(D, C - 4, "1", 26, hem); col(D, C + 4, "1", 26, hem)
        row(D, cuff, "k", 0, L); row(D, cuff, "k", R, 47)
    elif kind == "tech-crop":  # dark cropped tech top: shoulder plates and a light seam
        row(D, 29, "1", L - 2, C - 3); row(D, 29, "1", C + 3, R + 2)
        for (x, y) in list(D):
            if D[(x, y)] != "1" and y <= 28:
                D[(x, y)] = "w"
        col(D, C, "w", 30, hem - 1)
    elif kind == "cuello-alto":  # a turtleneck: ribbed collar, a band of the second color across the chest
        row(D, 25, "2", C - 4, C + 4); row(D, 26, "2", C - 4, C + 4)
        for x in range(C - 4, C + 5, 2):
            put(D, [(x, 25)], "1")
        for y in (36, 37, 38):
            row(D, y, "k")
    return D


def bottom(body, kind):
    P = Base(body)
    L, R = Shape(body)
    hands = {p for p in P if p[1] <= 50 and (p[0] <= L or p[0] >= R)}  # the hands rest on the hips: not cloth
    P = {p: c for p, c in P.items() if p not in hands}
    if kind in ("falda", "plisada", "falda-larga"):  # a clean flared shape, drawn on its own (no body underneath)
        end = 66 if kind == "falda-larga" else 56
        D = {}
        for y in range(47, end + 1):
            hw = 7 + (y - 47) * 2 // 5 if kind != "falda-larga" else 7 + (y - 47) // 3
            for x in range(C - hw, C + hw + 1):
                D[(x, y)] = "1" if x in (C - hw, C + hw) or y == end else "3"
        row(D, 47, "2")
        pleats = (C - 4, C, C + 4) if kind == "falda" else tuple(range(C - 6, C + 7, 3)) if kind == "plisada" else (C - 3, C + 3)
        for y in range(49, end):
            hw = 7 + (y - 47) * 2 // 5 if kind != "falda-larga" else 7 + (y - 47) // 3
            for x0 in pleats:
                x = C + round((x0 - C) * hw / 7)  # the pleats fan out with the skirt
                if D.get((x, y)) == "3":
                    D[(x, y)] = "2"
            if D.get((C - hw + 1, y)) == "3":
                D[(C - hw + 1, y)] = "4"  # light from the left
        if kind == "falda-larga":
            row(D, end - 1, "w")
        return D
    end = {"short": 55, "bermuda": 59}.get(kind, 66)
    D = cloth(P, lambda x, y: 47 <= y <= end, bulk=1)
    row(D, 47, "2")  # waistband
    row(D, 48, "2", C - 1, C + 1)
    if kind == "cargo":
        row(D, 54, "1", 0, C - 4); row(D, 54, "1", C + 4, 47)
        put(D, [(C - 7, 55), (C - 6, 55), (C + 6, 55), (C + 7, 55)], "w")
    elif kind == "vaquero":
        put(D, [(C - 4, 49), (C - 3, 50), (C + 4, 49), (C + 3, 50)], "w")
    elif kind == "raya":  # a stripe down the outside of each leg
        for (x, y) in list(D):
            if y >= 49 and D[(x, y)] != "1" and ((x - 1, y) not in D or (x + 1, y) not in D):
                D[(x, y)] = "w"
    elif kind == "dos-tonos":  # the lower legs in a second color
        for (x, y) in list(D):
            if y >= 58 and D[(x, y)] != "1":
                D[(x, y)] = "k"
        row(D, 58, "1")
    elif kind == "rodilla":  # knee pads in a second color
        for (x, y) in list(D):
            if 57 <= y <= 61 and D[(x, y)] != "1":
                D[(x, y)] = "k"
    elif kind == "neon":  # piping down the front of each leg
        for x in (C - 4, C + 4):
            col(D, x, "w", 49, end - 1)
    elif kind == "panel":  # the outer half of each leg in a second color
        for (x, y) in list(D):
            if y >= 49 and D[(x, y)] != "1" and abs(x - C) >= 6:
                D[(x, y)] = "k"
    if end >= 60:
        for (x, y) in list(D):  # a crease at the knees
            if y == 58 and abs(x - C) in (4, 5) and D[(x, y)] not in ("1",):
                D[(x, y)] = "2"
    return D


def shoes(body, kind):
    P = Base(body)
    start = {"zapatillas": 66, "botas": 60, "sandalias": 69, "vestir": 67, "tacones": 67, "led": 66, "botines": 63,
             "botas-correas": 58}[kind]
    D = cloth(P, lambda x, y: y >= start, bulk=1 if kind in ("botas", "botas-correas", "botines") else 0)
    if kind == "tacones":
        for x in (C - 3, C - 2, C + 2, C + 3):
            D.pop((x, 71), None)
    for x in range(48):
        if (x, 71) in D:
            D[(x, 71)] = "w" if kind == "led" else "1"
        if (x, 70) in D and D[(x, 70)] != "1":
            D[(x, 70)] = "w" if kind in ("zapatillas", "botines", "led") else "4" if kind == "vestir" else "2"
    if kind == "sandalias":
        for (x, y) in list(D):
            if y == 69 and x % 2:
                D[(x, y)] = "1"
    if kind == "botines":
        row(D, 63, "w"); row(D, 66, "k")
    if kind == "botas-correas":
        for y in (60, 63, 66):
            row(D, y, "k")
    return D


def dress(body):
    """A long dress: straps, a fitted bodice and a flared skirt with a gold scroll."""
    P = Base(body)
    L, R = Shape(body)
    Body = cloth(P, lambda x, y: 30 <= y <= 47 and L < x < R)
    S = {(x, y) for y in range(47, 68) for x in range(C - 8 - (y - 47) // 3, C + 9 + (y - 47) // 3)}
    D = cloth({**{p: (249, 193, 157) for p in S}}, lambda x, y: (x, y) in S)
    D.update(Body)
    D.update({(x, y): "1" for y in range(26, 30) for x in (C - 4, C + 4)})
    row(D, 30, "w", L + 1, R - 1)
    row(D, 41, "w", L + 1, R - 1)
    T = ["01000", "10100", "00101", "00010", "00000"]
    for (x, y), k in list(D.items()):
        if k != "1" and 49 <= y <= 64 and T[y % 5][x % 5] == "1":
            D[(x, y)] = "w"
    row(D, 67, "w")
    return D


def tuxedo(body):
    """Jacket with satin lapels over a white shirt and a bow tie; trousers with a satin stripe."""
    D = top(body, "chaqueta")
    for y in range(26, 37):
        w = max(0, (36 - y) // 2)
        put(D, [(x, y) for x in range(C - w, C + w + 1)], "s")
        put(D, [(C - w - 1, y), (C + w + 1, y), (C - w - 2, y), (C + w + 2, y)], "4")
    put(D, [(C - 2, 27), (C - 1, 27), (C + 1, 27), (C + 2, 27), (C - 2, 28), (C + 2, 28)], "k")
    put(D, [(C, 27)], "1")
    col(D, C, "1", 37, 48)
    put(D, [(C - 1, 40), (C - 1, 44)], "w")
    D.update(bottom(body, "raya"))
    return D


# ---------------- head and face ----------------
# The head spans x 15-33, its top is y 7, the eyebrows y 18 and the eyes y 19-20.
def ellipse(cx, cy, rx, ry) -> set:
    return {(x, y) for y in range(int(cy - ry) - 1, int(cy + ry) + 2) for x in range(int(cx - rx) - 1, int(cx + rx) + 2)
            if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0}


HATS = ("gorro", "gorro-pompon", "gorra", "gorra-ladeada", "sombrero-ala", "sombrero-pluma", "bucket", "capucha")  # they hide the hair on top
BRIM = 13  # under a hat, the hair over the head only shows from here down


def head_item(kind) -> dict:
    D = {}

    def fill(S, k="3"):
        for p in S:
            D[p] = k

    if kind == "diadema-gato":  # a headband with cat ears
        # the band lies on top of the hair (its crown is at y 2 for most styles), the ears stand on it
        band = {(x, y) for (x, y) in ellipse(24, 13, 10.5, 11) if y <= 9} - ellipse(24, 14.2, 9.5, 10.6)
        fill(band)
        for side in (-1, 1):
            cx = 24 + side * 6
            ear = {(cx + j, 5 - i) for i in range(7) for j in range(-(6 - i) // 2 - 1, (6 - i) // 2 + 2)}
            inner = {(cx + j, 5 - i) for i in range(1, 5) for j in range(-(5 - i) // 2, (5 - i) // 2 + 1)}
            fill(ear)
            fill(inner, "w")
    elif kind in ("gorro", "gorro-pompon"):  # a beanie with a folded brim
        fill({(x, y) for (x, y) in ellipse(24, 13, 10.5, 8.5) if y <= 15})
        fill({(x, y) for x in range(14, 35) for y in (14, 15, 16)}, "w" if kind == "gorro-pompon" else "2")
        if kind == "gorro-pompon":
            fill(ellipse(24, 3, 2.6, 2.2), "w")
        for x in range(16, 34, 3):
            for y in range(7, 13):
                if (x, y) in D and D[(x, y)] == "3":
                    D[(x, y)] = "2"
    elif kind == "gorra":  # a cap seen from the front: crown, a logo, the visor
        fill({(x, y) for (x, y) in ellipse(24, 12, 10, 7.5) if y <= 14})
        fill({(x, y) for y in (14, 15, 16) for x in range(16 - (y == 14), 33 + (y == 14)) if not (y == 16 and abs(x - 24) > 6)}, "k")
        fill({(21, 10), (22, 9), (23, 10), (24, 9), (25, 10), (26, 9), (27, 10)}, "w")
    elif kind == "sombrero-ala":  # a wide-brimmed hat with a band
        fill({(x, y) for (x, y) in ellipse(24, 10, 7, 6) if y <= 12})
        fill({(x, y) for x in range(9, 40) for y in (12, 13)} | {(x, 14) for x in range(11, 38)})
        fill({(x, 11) for x in range(17, 32)}, "w")
        fill({(10, 14), (38, 13), (13, 15), (35, 15)}, "w")
    elif kind == "sombrero-pluma":  # a pointed hunter's hat with a feather
        fill({(x, y) for y in range(4, 14) for x in range(24 - (y - 2) // 1, 25 + (y - 4) // 1) if abs(x - 22) <= y - 2} & ellipse(24, 12, 11, 9))
        fill({(x, y) for x in range(12, 37) for y in (13, 14)})
        fill({(31, 7), (32, 6), (33, 5), (34, 4), (32, 7), (33, 6), (34, 5)}, "w")
        fill({(x, 12) for x in range(16, 32)}, "k")
    elif kind == "bucket":  # a bucket hat
        fill({(x, y) for (x, y) in ellipse(24, 11, 9, 6.5) if y <= 13})
        fill({(x, y) for y in (13, 14, 15) for x in range(13 - (y - 13), 36 + (y - 13))})
        fill({(x, 13) for x in range(15, 34)}, "k")
    elif kind == "capucha":  # a hood over the hair, the face in its shadow
        S = ellipse(24, 15, 12.5, 13.5)
        fill({(x, y) for (x, y) in S if y <= 28})
        fill({(x, y) for (x, y) in ellipse(24, 18, 8.5, 9) if y >= 10}, None)
        for p in [p for p in D if D[p] is None]:
            del D[p]
        for (x, y) in list(D):
            if (x, y) in ellipse(24, 18, 9.6, 10.2) and y >= 9:
                D[(x, y)] = "w"
    return {(x - 1, y): k for (x, y), k in D.items()}  # drawn around x 24; the head is around x 23


def face_item(kind) -> dict:
    D = {}
    if kind == "mascara":  # a mask over the nose and the mouth
        for y in range(21, 26):
            for x in range(17 + max(0, y - 23), 32 - max(0, y - 23)):
                D[(x, y)] = "3"
        for x in (19, 21, 27, 29):
            D[(x, 23)] = "2"
        D.update({(x, 21): "w" for x in range(18, 31)})
    elif kind == "gafas":  # shades: a dark frame, tinted lenses with a glint
        for cx in (20, 28):
            for x in range(cx - 3, cx + 4):
                for y in range(17, 22):
                    edge = x in (cx - 3, cx + 3) or y in (17, 21)
                    D[(x, y)] = "1" if edge else "k"
            D[(cx - 1, 18)] = D[(cx - 2, 19)] = "w"
        for x in range(23, 26):
            D[(x, 18)] = "1"
        for y in (17, 18):
            D[(16, y)] = D[(32, y)] = "1"
    return {(x - 1, y): k for (x, y), k in D.items()}  # drawn around x 24; the head is around x 23


def outlined(D, C_):
    """Head and face items: their own outline around the shape, colors by key."""
    P = pal(C_["3"])
    out = {}
    for (x, y), k in D.items():
        if k == "1":
            out[(x, y)] = P["1"]
        elif any((x + dx, y + dy) not in D for dx, dy in N4):
            out[(x, y)] = P["1"] if k in ("3", "2") else mix(C_.get(k, P["3"]) if k in C_ else P["3"], (0, 0, 0), 0.45)
        else:
            out[(x, y)] = P[k] if k in P else C_[k]
    for (x, y), k in D.items():  # light from the top left
        if k == "3" and (x - 1, y) in D and (x, y - 1) in D and ((x - 2, y) not in D or (x, y - 2) not in D):
            out[(x, y)] = P["4"]
    return out


# id: (name, slot, price, line, drawing, colors)
#   slot: top | bottom | shoes | outfit (an outfit replaces top, bottom and shoes) | head | face
#   line: inicial (the free starter clothes, not sold) | basico | lujo | vibe (boosters only) | urbana
#   colors: {"3": cloth, "w": details, "k": second color / dark details, "s": shirt}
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
    # made for one member (EXCLUSIVE): not sold, not sellable, given to them
    "camisa-leopardo": ("Camisa de leopardo", "top", 0, "exclusivo", "leopardo", {"3": (196, 146, 74), "k": (32, 32, 36), "w": (206, 208, 216)}),
    "chandal-grafiti": ("Chándal grafiti", "bottom", 0, "exclusivo", "chandal", {"3": (50, 52, 56), "w": (236, 236, 232), "k": (196, 146, 74)}),
    "botas-plataforma": ("Botas de plataforma", "shoes", 0, "exclusivo", "botas", {"3": (30, 28, 32)}),
    "pendientes-plata": ("Pendientes de plata", "face", 0, "exclusivo", "pendientes", {"3": (206, 208, 216)}),
    "top-chaleco": ("Top verde con chaleco", "top", 0, "exclusivo", "chaleco-crop", {"3": (84, 128, 66), "k": (34, 36, 40), "w": (236, 138, 44)}),
    "cargo-cuadros": ("Cargo negro de cuadros", "bottom", 0, "exclusivo", "cargo-cuadros", {"3": (40, 40, 46), "w": (232, 232, 236), "k": (170, 110, 230)}),
    "botines-lila": ("Zapatillas altas lila", "shoes", 0, "exclusivo", "botines-lila", {"3": (36, 34, 40), "w": (240, 240, 244), "k": (164, 100, 226)}),
    "gafas-lila": ("Gafas redondas lila", "face", 0, "exclusivo", "gafas-lila", {"3": (156, 100, 214)}),
    "gorra-ladeada": ("Gorra ladeada", "head", 0, "exclusivo", "gorra-ladeada", {"3": (34, 34, 40), "k": (150, 96, 210), "w": (240, 240, 244)}),
}

# What only some members get: {user id: {"bodies", "hair", "hair_colors", "items"}}. Their items are theirs from the start.
EXCLUSIVE = {
    916770626356781087: {"bodies": ["c"], "hair": ["wolf", "trenzas"], "hair_colors": ["cobrizo", "negro-mechas"],
                         "items": ["camisa-leopardo", "chandal-grafiti", "botas-plataforma", "pendientes-plata",
                                   "top-chaleco", "cargo-cuadros", "botines-lila", "gafas-lila", "gorra-ladeada"]},
}
EXCLUSIVE_OPTIONS = {"bodies": {b for V in EXCLUSIVE.values() for b in V["bodies"]},
                     "hair": {h for V in EXCLUSIVE.values() for h in V["hair"]},
                     "hair_colors": {c for V in EXCLUSIVE.values() for c in V["hair_colors"]}}


def Allowed(user_id, kind: str) -> set:
    """The exclusive options (bodies, hair, hair_colors, items) this member has."""
    return set((EXCLUSIVE.get(int(user_id or 0)) or {}).get(kind, []))

# The street line: ten sets of four (something for the head or the face, a top, a bottom, shoes), each in its colors.
# Drawn here after the clothing pack LOJI holds a license for.
SETS = {
    # key: (set name, (head kind, slot), top kind, bottom kind, shoes kind, main, second, details)
    "neko": ("Neko Lila", ("diadema-gato", "head"), "plumifero", "panel", "botines", (150, 118, 226), (236, 232, 248), (88, 62, 150)),
    "nieve": ("Nieve", ("gorro", "head"), "crop", "raya", "zapatillas", (236, 238, 244), (44, 52, 84), (236, 238, 244)),
    "mandarina": ("Mandarina", ("gorro-pompon", "head"), "deportiva", "dos-tonos", "zapatillas", (240, 122, 52), (40, 132, 104), (40, 132, 104)),
    "neon": ("Neón", ("gorra", "head"), "tech", "rodilla", "botines", (36, 46, 78), (44, 172, 240), (44, 172, 240)),
    "fucsia": ("Fucsia", ("sombrero-ala", "head"), "capa", "neon", "zapatillas", (214, 46, 112), (64, 172, 92), (64, 172, 92)),
    "bosque": ("Bosque", ("sombrero-pluma", "head"), "tunica", "falda-larga", "botas-correas", (40, 132, 100), (112, 72, 42), (224, 172, 62)),
    "escarlata": ("Escarlata", ("bucket", "head"), "acolchada", "panel", "zapatillas", (212, 52, 42), (42, 52, 92), (240, 210, 190)),
    "sol": ("Sol", ("capucha", "head"), "abierta", "neon", "zapatillas", (246, 182, 40), (42, 52, 92), (246, 182, 40)),
    "sombra": ("Sombra", ("mascara", "face"), "tech-crop", "rodilla", "zapatillas", (52, 62, 92), (30, 36, 56), (150, 160, 190)),
    "menta": ("Menta", ("gafas", "face"), "cuello-alto", "dos-tonos", "zapatillas", (110, 226, 196), (40, 50, 82), (236, 244, 250)),
}
_HEAD_NAMES = {"diadema-gato": "Diadema de gato", "gorro": "Gorro", "gorro-pompon": "Gorro de pompón", "gorra": "Gorra",
               "sombrero-ala": "Sombrero de ala", "sombrero-pluma": "Sombrero con pluma", "bucket": "Gorro pescador",
               "capucha": "Capucha", "mascara": "Máscara", "gafas": "Gafas"}
_TOP_NAMES = {"plumifero": "Plumífero", "crop": "Chaqueta corta", "deportiva": "Jersey deportivo", "tech": "Chaqueta tech",
              "capa": "Chaqueta capa", "tunica": "Túnica", "acolchada": "Chaqueta acolchada", "abierta": "Chaqueta abierta",
              "tech-crop": "Top tech", "cuello-alto": "Jersey de cuello alto"}
for _k, (_set, (_h, _hs), _t, _b, _s, _m, _2, _w) in SETS.items():
    _c = {"3": _m, "k": _2, "w": _w, "s": _w}
    ITEMS[f"{_k}-{_hs}"] = (f"{_HEAD_NAMES[_h]} {_set}", _hs, 1500 if _hs == "head" else 1200, "urbana", _h,
                            {"3": _m if _h not in ("mascara", "gafas") else _2, "k": _2, "w": _w})
    ITEMS[f"{_k}-top"] = (f"{_TOP_NAMES[_t]} {_set}", "top", 3500, "urbana", _t, _c)
    ITEMS[f"{_k}-bottom"] = (f"{'Falda' if _b.startswith('falda') else 'Pantalón'} {_set}", "bottom", 2500, "urbana", _b,
                             {"3": _m if _b != "falda-larga" else _m, "k": _2, "w": _w})
    ITEMS[f"{_k}-shoes"] = (f"{'Botas' if 'botas' in _s else 'Botines' if _s == 'botines' else 'Zapatillas'} {_set}", "shoes", 500,
                            "urbana", _s, {"3": _m if _k not in ("bosque",) else _2, "k": _2, "w": _w})

# Prices up 15 % (December 2026, against inflation), rounded to 50; the free starter clothes stay free.
RAISE = 0.15
ITEMS = {K: (V[0], V[1], (round(V[2] * (1 + RAISE) / 50) * 50 if V[2] else 0), *V[3:]) for K, V in ITEMS.items()}

LINES = {"basico": "Básicos", "urbana": "Urbana", "lujo": "Lujo", "vibe": "Vibe (boosters)", "exclusivo": "Solo tuyo"}
SLOTS = ("top", "bottom", "shoes", "outfit", "head", "face")


def garment(item: str, body: str) -> dict:
    """{(x, y): color} of a garment on a body."""
    _, slot, _, _, kind, colors = ITEMS[item]
    if kind in DRAWN:
        return DRAWN[kind](body, colors)
    if slot == "head":
        return outlined(head_item(kind), {**colors, "2": None} if False else colors)
    if slot == "face":
        return outlined(face_item(kind), colors)
    if kind == "vestido":
        D, D2 = dress(body), shoes(body, "tacones")
    elif kind == "smoking":
        D, D2 = tuxedo(body), shoes(body, "vestir")
    elif slot == "top":
        D, D2 = top(body, kind), {}
    elif slot == "bottom":
        D, D2 = bottom(body, kind), {}
    else:
        D, D2 = shoes(body, kind), {}
    Cp = pal(colors["3"])
    Extra = {"w": colors.get("w", (236, 236, 236)), "k": colors.get("k", mul(colors["3"], 0.45)), "s": colors.get("s", (246, 246, 244))}
    out = {}
    if D2:  # an outfit's own shoes, in its detail color for the heels and black for the rest
        S = pal(colors["w"] if kind == "vestido" else (24, 24, 28))
        out.update({p: S[k] if k in S else Extra.get(k, S["3"]) for p, k in D2.items()})
    out.update({p: Cp[k] if k in Cp else Extra[k] for p, k in D.items()})
    if kind == "led":  # the soles glow
        out.update({p: colors["w"] for p, k in D.items() if k == "w"})
    return out


# ---------------- the exclusive pieces: drawn straight in colour ----------------
def leopard(out: dict, D: dict, base):
    """Rosettes over the cloth: small dark spots with a warm rim, staggered."""
    spot, rim = mix(mul(base, 0.28), (40, 20, 10), 0.5), mul(base, 0.62)
    for (x, y), k in D.items():
        if k == "1" or (x, y) not in out:
            continue
        gx, gy = (x + (2 if (y // 3) % 2 else 0)) % 4, y % 3
        if (gx, gy) in ((0, 0), (1, 1)):
            out[(x, y)] = spot
        elif (gx, gy) == (1, 0):
            out[(x, y)] = rim


def leopard_shirt(body, colors):
    """A long open leopard shirt (to the thighs) over a black crop top, a chain with a long pendant."""
    P = Base(body)
    L, R = Shape(body)
    arm = lambda x: x <= L or x >= R
    D = cloth(P, lambda x, y: 25 <= y <= 60 and (not arm(x) or y <= 45) and not (y == 25 and abs(x - C) > 4), bulk=1)
    for (x, y) in list(D):  # open at the front: the crop top, the belly and the trousers show
        if abs(x - C) <= 4 and y >= 26:
            del D[(x, y)]
    for y in range(26, 61):
        for x in (C - 5, C + 5):
            if (x, y) in D:
                D[(x, y)] = "w"
    for x in list(range(0, L + 1)) + list(range(R, 48)):
        if (x, 45) in D:
            D[(x, 45)] = "1"
    row(D, 60, "1")
    Cp = pal(colors["3"])
    out = {p: Cp[k] if k in Cp else mix(colors["3"], (255, 240, 200), 0.45) for p, k in D.items()}
    leopard(out, D, colors["3"])
    top, chain = colors["k"], colors["w"]
    for y in range(31, 41):
        for x in range(C - 4, C + 5):
            if (x, y) in P:
                out[(x, y)] = mul(top, 0.6) if y in (31, 40) else mix(top, (255, 255, 255), 0.12) if y == 32 else top
    dull = mul(chain, 0.74)
    for p in [(C - 4, 26), (C - 3, 27), (C - 2, 28), (C - 1, 29), (C + 4, 26), (C + 3, 27), (C + 2, 28), (C + 1, 29), (C, 30)]:
        out[p] = chain
    for y in range(31, 37):
        out[(C, y)] = chain if y % 2 else dull
    out[(C + 1, 34)] = dull
    out[(C + 1, 36)] = chain
    return out


def sweatpants(body, colors):
    """Baggy sweatpants, bunched at the ankles, a hand-drawn symbol and a word down one leg; a leopard waistband over them."""
    P = Base(body)
    L, R = Shape(body)
    hands = {p for p in P if p[1] <= 50 and (p[0] <= L or p[0] >= R)}
    P = {p: c for p, c in P.items() if p not in hands}
    D = cloth(P, lambda x, y: 47 <= y <= 67, bulk=2)
    row(D, 48, "2")
    row(D, 65, "2")
    for (x, y) in list(D):
        if y in (57, 63) and abs(x - C) in (4, 5) and D[(x, y)] != "1":
            D[(x, y)] = "2"
    Cp = pal(colors["3"])
    out = {p: Cp[k] for p, k in D.items()}
    band = colors["k"]
    for x in range(48):
        for y in (46, 47):
            if (x, y) in P:
                out[(x, y)] = band if (x + y) % 3 else mix(mul(band, 0.28), (40, 20, 10), 0.5)
    W = colors["w"]
    for p in [(C - 6, 51), (C - 5, 51), (C - 4, 51), (C - 7, 52), (C - 3, 52), (C - 7, 53), (C - 3, 53), (C - 7, 54), (C - 3, 54),
              (C - 6, 55), (C - 5, 55), (C - 4, 55), (C - 6, 52), (C - 4, 54), (C - 5, 53), (C - 4, 52), (C - 6, 54)]:
        out[p] = W
    for y in range(58, 65):
        if y % 3:
            out[(C - 5, y)] = W
        if y % 3 == 1:
            out[(C - 4, y)] = W
    return out


def earrings(body, colors):
    """Silver drops from both ears, a little longer on the left."""
    c, d = colors["3"], mul(colors["3"], 0.74)
    return {(15, 22): c, (15, 23): d, (15, 24): c, (15, 25): c, (31, 22): c, (31, 23): d, (31, 24): c}


def rig_top(body, colors):
    """A green crop tee with short sleeves and an orange stripe on each, under a black dotted vest held by grey straps,
    with a small metal box on the chest (a green screen, two bolts); a black sleeve on the left forearm, a red cord
    bracelet on the right wrist."""
    P = Base(body)
    L, R = Shape(body)
    arm = lambda x: x <= L or x >= R
    D = cloth(P, lambda x, y: 25 <= y <= 40 and (not arm(x) or y <= 31) and not (y == 25 and abs(x - C) > 4), bulk=1)
    for x in list(range(0, L + 1)) + list(range(R, 48)):
        if (x, 31) in D:
            D[(x, 31)] = "1"
    row(D, 40, "1")
    Cp = pal(colors["3"])
    out = {p: Cp[k] for p, k in D.items()}
    stripe = colors["w"]
    for y in range(27, 31):  # the orange stripe down the outside of each sleeve
        xs = sorted(x for (x, yy) in D if yy == y and D[(x, yy)] != "1" and arm(x))
        for x in (xs[:1] + xs[-1:]) if xs else []:
            out[(x, y)] = stripe if y % 3 else mul(stripe, 0.82)
        if y == 30:  # and round the hem
            for x in xs:
                out[(x, y)] = stripe
    vest, strap, metal = colors["k"], (112, 116, 124), (176, 180, 188)
    dot = mix(vest, (255, 255, 255), 0.22)
    for y in range(29, 38):  # the vest over the chest, a little narrower than the tee: the green shows below it
        for x in range(L + 2, R - 1):
            if (x, y) in P:
                edge = x in (L + 2, R - 2) or y == 37
                out[(x, y)] = mul(vest, 0.55) if edge else dot if (x + 2 * y) % 4 == 0 else vest
    for y in range(25, 30):  # straps over the shoulders
        for x in (C - 5, C + 5):
            if (x, y) in P:
                out[(x, y)] = strap if y % 2 else mul(strap, 0.8)
    for y in range(30, 35):  # the metal box: a rim, a green screen, two bolts
        for x in range(C - 3, C + 4):
            rim = y in (30, 34) or x in (C - 3, C + 3)
            out[(x, y)] = mul(metal, 0.6) if rim else metal
    for x in range(C - 2, C + 3):
        out[(x, 31)] = (176, 204, 90) if x != C + 2 else (126, 156, 62)
        out[(x, 32)] = (126, 156, 62)
    out[(C - 2, 33)] = out[(C + 2, 33)] = (240, 242, 246)
    out[(C, 33)] = mul(metal, 0.75)
    sleeve = (30, 30, 34)
    for (x, y) in P:  # the black sleeve on the left forearm (on the right of the picture), to the wrist
        if x >= R and 35 <= y <= 46:
            out[(x, y)] = mul(sleeve, 0.6) if (x + 1, y) not in P or (x - 1, y) not in P else sleeve if (x + y) % 5 else (48, 48, 54)
    cord = (196, 44, 52)
    for x in range(0, L + 1):  # a red cord bracelet on the right wrist
        if (x, 45) in P:
            out[(x, 45)] = cord if x % 2 else (240, 236, 230)
    return out


def checked_cargo(body, colors):
    """Baggy black cargo trousers with a checkered belt, a pocket on the left thigh, a strap hanging from the belt and
    a white zigzag down one leg."""
    P = Base(body)
    L, R = Shape(body)
    hands = {p for p in P if p[1] <= 50 and (p[0] <= L or p[0] >= R)}
    P = {p: c for p, c in P.items() if p not in hands}
    D = cloth(P, lambda x, y: 47 <= y <= 67, bulk=2)
    row(D, 65, "2")
    for (x, y) in list(D):
        if y in (56, 61) and abs(x - C) in (4, 5) and D[(x, y)] != "1":
            D[(x, y)] = "2"
    Cp = pal(colors["3"])
    out = {p: Cp[k] for p, k in D.items()}
    W, K = colors["w"], (24, 24, 28)
    for x in range(48):  # the checkered belt
        for y in (46, 47):
            if (x, y) in P:
                out[(x, y)] = W if (x + y) % 2 else K
    out[(C, 46)] = out[(C, 47)] = (176, 180, 188)  # the buckle
    pocket = [(x, y) for x in range(C + 4, C + 9) for y in range(53, 58)]
    for (x, y) in pocket:  # a cargo pocket on the left thigh (right of the picture)
        if (x, y) in out:
            out[(x, y)] = mul(colors["3"], 0.62) if x in (C + 4, C + 8) or y in (53, 57) else mix(colors["3"], W, 0.1)
    for y in range(48, 56):  # a grey strap hanging from the belt, with a buckle
        if (C - 6, y) in out:
            out[(C - 6, y)] = (112, 116, 124) if y != 52 else (190, 194, 200)
    for x0, y0 in ((C - 7, 58), (C - 6, 62), (C + 3, 60)):  # grey slashes across the legs
        for i in range(3):
            if (x0 + i, y0 - i) in out:
                out[(x0 + i, y0 - i)] = (150, 152, 160)
    lila = colors["k"]
    for y in (49, 50):  # a lilac keyring on the strap
        out[(C - 7, y)] = lila
    return out


def lilac_sneakers(body, colors):
    """Black high-top sneakers with lilac laces and white soles."""
    D = shoes(body, "botines")
    Cp = pal(colors["3"])
    out = {}
    for (x, y), k in D.items():
        out[(x, y)] = Cp[k] if k in Cp else Cp["3"]
    for (x, y) in D:
        if y == 71:
            out[(x, y)] = mul(colors["w"], 0.7)
        elif y == 70:
            out[(x, y)] = colors["w"]
        elif y in (64, 66, 68) and D[(x, y)] != "1" and abs(x - C) >= 3:
            out[(x, y)] = colors["k"]
    return out


def round_shades(body, colors):
    """Small round sunglasses with lilac lenses and a thin dark frame."""
    out = {}
    frame, lens = (36, 30, 44), colors["3"]
    for cx in (19, 27):
        for x in range(cx - 3, cx + 3):
            for y in range(17, 22):
                corner = x in (cx - 3, cx + 2) and y in (17, 21)
                if corner:
                    continue
                edge = x in (cx - 3, cx + 2) or y in (17, 21)
                out[(x, y)] = frame if edge else lens if y > 18 else mix(lens, (255, 255, 255), 0.35)
        out[(cx - 1, 18)] = (250, 246, 255)
    for x in (22, 23):
        out[(x, 18)] = frame
    out[(15, 18)] = out[(31, 18)] = frame
    return out


def side_cap(body, colors):
    """A black cap with a lilac under-brim and a small white spark on the front."""
    D = {}
    crown = {(x, y) for (x, y) in ellipse(24, 12, 10, 7.5) if y <= 14}
    for p in crown:
        D[p] = "3"
    for y in (14, 15):
        for x in range(15 - (y == 14), 34 + (y == 14) + 3):
            D[(x, y)] = "k" if y == 15 else "3"
    for x in range(17, 31):
        D[(x, 16)] = "k"
    for x in range(30, 37):  # the visor tilted to one side
        D[(x, 16)] = "3"
    for p in [(25, 7), (24, 8), (23, 9), (24, 9), (25, 9), (24, 10), (23, 11)]:  # a little white lightning bolt
        D[p] = "w"
    for x in range(16, 33, 4):
        for y in range(8, 13):
            if D.get((x, y)) == "3":
                D[(x, y)] = "2"
    return outlined({(x - 1, y): k for (x, y), k in D.items()}, colors)


DRAWN = {"leopardo": leopard_shirt, "chandal": sweatpants, "pendientes": earrings, "chaleco-crop": rig_top,
         "cargo-cuadros": checked_cargo, "botines-lila": lilac_sneakers, "gafas-lila": round_shades, "gorra-ladeada": side_cap}


# ---------------- hair ----------------
# Each style is a silhouette made of a few shapes (the crown, a fringe, sides, buns...) drawn on a smaller head and
# scaled to this one (HAIR_MAP), plus, if it wants, its own darker strands. hair_layer shades every style the same way:
# outline, light from the upper left, a broken band of shine that follows the crown, strands, darker tips and a soft
# shadow on the forehead.
def rows(spec: dict) -> set:
    return {(x, y) for y, segs in spec.items() for a, b in segs for x in range(a, b + 1)}


def oval(cx, cy, rx, ry) -> set:
    return {(x, y) for y in range(int(cy - ry), int(cy + ry) + 2) for x in range(int(cx - rx), int(cx + rx) + 2)
            if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0}


def sides(y0, y1, left=(23, 27), right=(37, 41), wave=0, taper=2) -> set:
    """Hair down both sides of the face, from y0 to y1, its last rows narrowing to a point."""
    out = set()
    for y in range(y0, y1 + 1):
        w = [0, 1, 1, 0, -1, -1][y % 6] * wave if wave else 0
        cut = max(0, taper - (y1 - y)) if taper else 0
        for a, b in (left, right):
            out |= {(x + w, y) for x in range(a + cut, b - cut + 1)}
    return out


CROWN = rows({17: [(29, 35)], 18: [(27, 37)], 19: [(26, 38)], 20: [(25, 39)], 21: [(25, 39)], **{y: [(24, 40)] for y in range(22, 27)}})
TALL = CROWN | rows({15: [(30, 34)], 16: [(28, 36)], 17: [(27, 37)]})
FRINGES = {
    "part": rows({27: [(24, 29), (31, 34), (36, 40)], 28: [(24, 28), (32, 33), (37, 40)], 29: [(24, 27), (38, 40)], 30: [(24, 26), (39, 40)]}),
    "blunt": rows({27: [(24, 40)], 28: [(24, 40)], 29: [(24, 26), (38, 40)], 30: [(24, 26), (38, 40)]}),
    "spiky": rows({27: [(24, 40)], 28: [(24, 30), (32, 34), (36, 40)], 29: [(24, 26), (28, 29), (33, 33), (37, 37), (39, 40)],
                   30: [(24, 25), (28, 28), (39, 40)]}),
    "side": rows({27: [(24, 40)], 28: [(24, 26), (29, 40)], 29: [(24, 25), (32, 40)], 30: [(34, 40)], 31: [(35, 40)], 32: [(37, 40)]}),
    "temples": rows({27: [(24, 28), (35, 40)], 28: [(24, 26), (38, 40)], 29: [(24, 25), (39, 40)]}),
}


def spikes(points, width=2.6) -> set:
    """Fat spikes from the head towards each (x, y) tip: each one is a triangle that starts at the crown."""
    out = set()
    for tx, ty in points:
        bx, by = 32 + (tx - 32) * 0.55, 21 + (ty - 21) * 0.15
        n = max(abs(tx - bx), abs(ty - by)) or 1
        for i in range(int(n) + 1):
            t = i / n
            cx, cy = tx + (bx - tx) * t, ty + (by - ty) * t
            out |= oval(cx, cy, 0.6 + width * t, 0.6 + width * t)
    return out


def braid(x0, y0, n, step=(-0.25, 3)) -> tuple[set, set]:
    S, D = set(), set()
    for i in range(n):
        cx, cy = x0 + step[0] * i, y0 + step[1] * i
        S |= oval(cx, cy, 2.2, 1.9)
        D |= {(round(cx) - 1, round(cy) + 1), (round(cx), round(cy) + 2), (round(cx) + 1, round(cy) + 1)}
    return S, D


def styles() -> dict:
    H = {}
    H["corto"] = ("Corto", CROWN | FRINGES["part"], [])
    H["despeinado"] = ("Despeinado", CROWN | FRINGES["spiky"] | spikes([(23, 15), (29, 13), (36, 13), (41, 16), (21, 21), (43, 21)], 2.4), [])
    H["puntas"] = ("Puntas", TALL | FRINGES["spiky"] | spikes([(20, 18), (25, 12), (32, 10), (39, 12), (44, 18), (19, 25), (45, 25)], 3)
                   | sides(27, 33, (23, 25), (39, 41), taper=2), [])
    H["lateral"] = ("Lateral", CROWN | FRINGES["side"] | sides(27, 34, (23, 26), (38, 41)), [])
    H["melena"] = ("Melena", CROWN | FRINGES["part"] | sides(27, 36, taper=1) | rows({37: [(24, 26), (38, 40)]}), [])
    H["flequillo"] = ("Flequillo", CROWN | FRINGES["blunt"] | sides(27, 38, (23, 27), (37, 41), taper=0) | rows({39: [(23, 27), (37, 41)]}), [])
    H["largo"] = ("Largo", CROWN | FRINGES["part"] | sides(27, 46, (22, 27), (37, 42), taper=3), [])
    H["ondulado"] = ("Ondulado", CROWN | FRINGES["side"] | sides(27, 47, (21, 27), (37, 43), wave=1, taper=3), [])
    rz = set()
    for cx, cy in [(24, 22), (27, 18), (31, 16), (35, 17), (39, 20), (41, 24), (23, 26), (41, 28), (23, 30), (41, 32),
                   (24, 34), (40, 35), (30, 18), (34, 19)]:
        rz |= oval(cx, cy, 2.6, 2.6)
    H["rizos"] = ("Rizos", rz | CROWN | FRINGES["part"], [])
    H["afro"] = ("Afro", oval(32, 21, 12.4, 10.2) | FRINGES["part"] | rows({31: [(22, 25), (39, 42)]}), [])
    H["coletas"] = ("Coletas", CROWN | FRINGES["blunt"] | oval(20.5, 31, 2.8, 8) | oval(43.5, 31, 2.8, 8) | oval(22.5, 22.5, 2.2, 2.2) | oval(41.5, 22.5, 2.2, 2.2),
                    [(21, 24), (22, 24), (42, 24), (43, 24)])
    t = oval(41, 17, 3, 3)
    for i in range(22):
        y = 17 + i
        cx = 43 + min(i, 6) * 0.5 - max(0, i - 14) * 0.3
        t |= oval(cx, y, 3.2 - max(0, i - 14) * 0.3, 1)
    H["coleta"] = ("Coleta", CROWN | FRINGES["part"] | t, [(41, 19), (42, 19), (42, 20)])
    H["mono"] = ("Moño", CROWN | FRINGES["part"] | oval(32, 13.5, 4.2, 3.4), [(30, 16), (34, 16)])
    H["chongos"] = ("Chongos", CROWN | FRINGES["blunt"] | oval(25.5, 15, 4, 3.8) | oval(38.5, 15, 4, 3.8), [(28, 18), (29, 18), (35, 18), (36, 18)])
    b, d = braid(23.5, 30, 6)
    H["trenza"] = ("Trenza", CROWN | FRINGES["side"] | rows({27: [(22, 27)], 28: [(22, 26)], 29: [(22, 25)]}) | b, sorted(d))
    H["cresta"] = ("Cresta", spikes([(29, 12), (32, 9), (35, 12)], 2.2) | rows({**{y: [(29, 35)] for y in range(14, 22)}, 13: [(30, 34)],
                                    22: [(29, 35)], 23: [(30, 34)]}), [(32, 15), (32, 18)])
    H["rapado"] = ("Rapado", rows({18: [(29, 35)], 19: [(27, 37)], 20: [(26, 38)], 21: [(26, 38)], **{y: [(25, 39)] for y in range(22, 25)},
                                   25: [(25, 27), (37, 39)], 26: [(25, 26), (38, 39)]}), [])
    # trenzas: a short blunt fringe with a few wisps, hair tucked behind the ears and two thin braids hanging in front
    # of the shoulders, tied at the top and the end
    bl, dl = braid(23.6, 31, 6, (-0.22, 2.6))
    br, dr = braid(40.4, 31, 6, (0.22, 2.6))
    fringe = rows({27: [(24, 40)], 28: [(24, 40)], 29: [(24, 27), (29, 30), (33, 34), (37, 40)], 30: [(24, 25), (29, 29), (39, 40)]})
    H["trenzas"] = ("Trenzas", CROWN | fringe | sides(27, 31, (23, 25), (39, 41), taper=1) | bl | br, sorted(dl | dr))
    # wolf: a messy wolf cut, a wispy fringe with strands between the eyes, layers down to the collarbone, two tufts on top
    top = {(x, y) for (x, y) in CROWN if y <= 24}
    wisps = rows({25: [(24, 40)], 26: [(24, 27), (29, 31), (33, 35), (37, 40)], 27: [(24, 26), (29, 30), (34, 35), (38, 40)],
                  28: [(24, 26), (30, 30), (34, 34), (38, 40)], 29: [(24, 25), (30, 30), (39, 40)], 30: [(24, 25), (39, 40)]})
    H["wolf"] = ("Wolf", top | wisps | sides(27, 38, (23, 26), (38, 41), taper=3) | rows({39: [(24, 24), (40, 40)], 40: [(24, 24), (40, 40)],
                                                                                        16: [(29, 30), (35, 36)]}),
                 [(31, 19), (34, 19), (26, 33), (39, 33), (25, 36), (39, 36)])
    return H


# the styles are drawn on a small head (x 26-38, top at y 21, eyebrows at y 28); this one is bigger
SX, SY = 1.3, 1.38


def to_head(S: set) -> set:
    """A shape drawn on the small head, scaled onto this one (each new pixel looks back at the one it came from)."""
    out = set()
    for X in range(SIZE[0]):
        for Y in range(-PAD, SIZE[1] - PAD):
            x, y = 32 + (X - C) / SX, 21 + (Y - 8) / SY
            if (round(x), round(y)) in S:
                out.add((X, Y))
    return out


def _scaled():
    out = {}
    for K, (Name, Shape_, Darks) in styles().items():
        S = to_head(Shape_)
        S -= {(x, y) for x in range(17, 32) for y in range(19, 22)}  # never over the eyes
        out[K] = (Name, S, to_head(set(Darks)))
    return out


_STYLES = _scaled()
HAIR = {K: (V[0], V[1]) for K, V in _STYLES.items()}
# inside the head where the forehead and the eyes are: the hair's shadow falls there
FACE = {(x, y) for x in range(16, 33) for y in range(9, 22)}


def hair_layer(style, color):
    H, Darks = _STYLES[style][1], set(_STYLES[style][2])
    Cl = pal(HAIR_COLORS[color])
    Deep = mix(Cl["2"], Cl["1"], 0.45)
    Shine = mix(Cl["3"], (255, 255, 255), 0.55)
    Top, Bottom, Span = {}, {}, {}
    for x, y in H:
        Top[x] = min(Top.get(x, y), y)
        Bottom[x] = max(Bottom.get(x, y), y)
        lo, hi = Span.get(y, (x, x))
        Span[y] = (min(lo, x), max(hi, x))
    out = {}
    for (x, y) in sorted(H):
        if any((x + dx, y + dy) not in H for dx, dy in N4):
            out[(x, y)] = Cl["1"]
            continue
        lo, hi = Span[y]
        d = y - Top[x]
        k = "3"
        if x >= hi - 2 or y >= Bottom[x] - 1:
            k = "2"
        if d in (2, 3, 4) and x <= lo + (hi - lo) * 0.62 and (x + d) % 6 != 0:
            k = "4"
        if d == 2 and lo + 4 <= x <= lo + 7:
            out[(x, y)] = Shine
            continue
        if color in STREAKS and d >= 4 and (x * 5 + y // 6) % 11 == 0 and k != "2":  # light streaks through the strands
            out[(x, y)] = STREAKS[color] if d % 4 else mix(STREAKS[color], Cl["3"], 0.4)
            continue
        if d >= 6 and (x * 7 + y // 4) % 4 == 0:  # strands
            k = "2" if k == "3" else k
            if k == "2" and d >= 9 and (x + y) % 3 == 0:
                out[(x, y)] = Deep
                continue
        out[(x, y)] = Cl[k]
    for p in Darks:
        if p in out and out[p] != Cl["1"]:
            out[p] = Deep
    if style in TIES:  # the hair ties
        tie, spots = TIES[style]
        for sx, sy in spots:
            X, Y = round(C + (sx - 32) * SX), round(8 + (sy - 21) * SY)
            for p in ((X, Y), (X + 1, Y)):
                if p in H:
                    out[p] = tie
            if (X, Y + 1) in H:
                out[(X, Y + 1)] = mul(tie, 0.7)
    if style in BEHIND:
        Body = {p for b in BODIES for p in Base(b) if p[1] >= 24}
        out = {p: c for p, c in out.items() if p not in Body}
    for (x, y) in H:  # the hair's shadow on the forehead
        if (x, y + 1) not in H and (x, y + 1) in FACE and y >= 12:
            out.setdefault((x, y + 1), (0, 0, 0, 60))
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
    hat = look.get("head") and ITEMS.get(look["head"], ("",) * 5)[4] in HATS
    L.append(f"hair:{look['hair']}:{look['hair_color']}" + (":gorro" if hat else ""))
    if look.get("face"):
        L.append(f"item:{look['face']}:{b}")
    if look.get("head"):
        L.append(f"item:{look['head']}:{b}")
    return L


def joined(H: dict) -> dict:
    """A ponytail drawn beside the head, not touching it: the gap between them filled with the hair at its left."""
    H = dict(H)
    for y in {y for _, y in H}:
        xs = sorted(x for x, yy in H if yy == y and x > C)
        for x0, x1 in zip(xs, xs[1:]):
            if 1 < x1 - x0 <= 3 and x0 >= C + 9:
                for x in range(x0 + 1, x1):
                    H[(x, y)] = H[(x0 - 1, y)] if (x0 - 1, y) in H else H[(x0, y)]
    return H


def Sprite(name: str) -> dict:
    kind, a, b, *hat = name.split(":")
    if kind == "hair":
        H = hair_layer(a, b)
        if a == "coleta":
            H = joined(H)
        if not hat:
            return H
        # under a hat only what it covers goes: a ponytail or pigtails come out under its sides, never above them
        side = a in ("coleta", "coletas")
        Out = {p: c for p, c in H.items() if p[1] >= BRIM or side and p[1] >= BRIM - 4 and not C - 11 <= p[0] <= C + 11}
        if side:  # each tail comes out from under the hat thin (half its width), then widens as it falls
            line = mix(pal(HAIR_COLORS[b])["1"], (0, 0, 0), 0.2)
            for sgn in (1, -1):
                tail = {p for p in Out if sgn * (p[0] - C) > 11}
                if not tail:
                    continue
                top = min(y for _, y in tail)
                for y in range(top, top + 8):
                    xs = sorted((x for x, yy in tail if yy == y), key=lambda x: sgn * x)  # inner (near the head) first
                    if not xs:
                        continue
                    keep = max(2, round(len(xs) * (0.5 + 0.5 * (y - top) / 8)))
                    for x in xs[keep:]:
                        Out.pop((x, y), None)
                    Out[(xs[keep - 1], y)] = line  # the new outer edge
                for x in {x for x, y in tail if y == top and (x, y) in Out}:
                    Out[(x, top)] = line  # and a top edge
        return Out
    if kind == "body":
        return body_layer(a, b)
    if kind == "eyes":
        return eyes_layer(a, b)
    return garment(a, b)


def Image_(pixels: dict) -> Image.Image:
    I = Image.new("RGBA", SIZE)
    for (x, y), c in pixels.items():
        if 0 <= x < SIZE[0] and 0 <= y + PAD < SIZE[1]:
            I.putpixel((x, y + PAD), c if len(c) == 4 else (*c, 255))
    return I


def Draw(look: dict) -> Image.Image:
    """A look as one image (SIZE, standing at FEET)."""
    Out = Image.new("RGBA", SIZE)
    for name in Layers(look):
        Out.alpha_composite(Image_(Sprite(name)))
    return Out


def Starter(rnd: random.Random | None = None) -> dict:
    """A random free look for someone new."""
    r = rnd or random.Random()
    return {"body": r.choice(PUBLIC_BODIES), "skin": r.choice(list(SKINS)), "eyes": r.choice(list(EYES)),
            "hair": r.choice(list(HAIR)), "hair_color": r.choice(list(HAIR_COLORS)[:7]),
            "top": r.choice([I for I in ITEMS if I.startswith("camiseta-basica")]),
            "bottom": r.choice([I for I in ITEMS if I.startswith("pantalon-basico")]),
            "shoes": "zapatillas-basicas", "outfit": None, "head": None, "face": None}


def Names() -> list[str]:
    N = [f"body:{b}:{s}" for b in BODIES for s in SKINS] + [f"eyes:{b}:{e}" for b in BODIES for e in EYES]
    N += [f"hair:{h}:{c}" for h in HAIR for c in HAIR_COLORS] + [f"hair:{h}:{c}:gorro" for h in HAIR for c in HAIR_COLORS]
    return N + [f"item:{i}:{b}" for i in ITEMS for b in BODIES]


def Build(out_dir: str = OUT_DIR) -> int:
    """Every layer into one sheet: {"v": the sheet's hash, "size": [w, h], "feet": [x, y], "neck": y, "hats": [item ids that hide the hair], "sprites": {name: [x, y]}}."""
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
        json.dump({"v": hashlib.sha256(Sheet.tobytes()).hexdigest()[:12], "size": list(SIZE), "feet": list(FEET), "neck": NECK, "hats": sorted(i for i, v in ITEMS.items() if v[4] in HATS), "sprites": Map}, f, separators=(",", ":"))
    return len(N)


if __name__ == "__main__":
    print(Build(), "sprites ->", os.path.abspath(OUT_DIR))
