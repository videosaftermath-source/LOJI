"""
Mini avatars for the Plaza: the same person as the big avatar (core/city/avatar.py) at the Plaza's scale, seen from
the four sides and walking. Drawn from the look: skin, eyes, hair style and colour, and each garment's kind and colours,
so every garment in the shop has its mini version without drawing it twice.

A sheet is COLS x ROWS frames of W x H: rows down, left, right, up; columns standing, step A, step B, waving (down).
The feet are at FEET in every frame.
"""

import io
from functools import lru_cache

from PIL import Image

from core.city import avatar as AV

W, H = 16, 28
FEET = (8, 26)  # the bottom of the shoes
DIRS = ("down", "left", "right", "up")
FRAMES = ("stand", "a", "b", "wave")
OUT = (26, 18, 26)


def shade(c, f):
    return tuple(max(0, min(255, round(v * f))) for v in c)


def light(c, t=0.28):
    return tuple(round(v + (255 - v) * t) for v in c)


class Grid:
    def __init__(self):
        self.p = {}

    def put(self, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            self.p[(x, y)] = c

    def rect(self, x0, y0, x1, y1, c):  # inclusive
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                self.put(x, y, c)

    def row(self, y, x0, x1, c):
        self.rect(x0, y, x1, y, c)

    def outline(self):
        """A dark line around everything (the pixel art way: the silhouette reads on any ground)."""
        Edge = set()
        for (x, y) in self.p:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                q = (x + dx, y + dy)
                if q not in self.p and 0 <= q[0] < W and 0 <= q[1] < H:
                    Edge.add(q)
        for q in Edge:
            self.p[q] = OUT

    def image(self, flip=False):
        I = Image.new("RGBA", (W, H))
        for (x, y), c in self.p.items():
            I.putpixel((W - 1 - x if flip else x, y), (*c, 255))
        return I


# ---------------- what the look says ----------------
def Colors(look: dict) -> dict:
    """The colours and kinds of a look, for drawing it small."""
    skin = AV.SKINS.get(look.get("skin"), AV.SKINS["clara"])[1]
    hair = AV.HAIR_COLORS.get(look.get("hair_color"), AV.HAIR_COLORS["castano"])
    eyes = AV.EYES.get(look.get("eyes"), AV.EYES["marron"])

    def item(slot):
        I = look.get(slot)
        if not I or I not in AV.ITEMS:
            return None
        V = AV.ITEMS[I]
        return {"kind": V[4], **{k: tuple(v) for k, v in V[5].items()}}

    return {"skin": skin, "hair": hair, "eyes": eyes, "style": look.get("hair") or "corto",
            "outfit": item("outfit"), "top": item("top"), "bottom": item("bottom"), "shoes": item("shoes")}


# ---------------- the body ----------------
def body(G, C, d, f):
    """Head, skin, eyes, then clothes. d: down / left / up (right is left mirrored). f: frame."""
    S, Sd = C["skin"], shade(C["skin"], 0.82)
    lift = -1 if f in ("a", "b") else 0  # a little bounce while walking
    o = lift
    # legs and feet (drawn first: clothes go over them)
    if d in ("down", "up"):
        L = (5, 7)
        R = (8, 10)
        lyL = 21 + (1 if f == "a" else 0)  # the foot that steps lands one pixel lower
        lyR = 21 + (1 if f == "b" else 0)
        if f == "stand" or f == "wave":
            lyL = lyR = 21
        G.rect(L[0], 17 + o, L[1], lyL + o, S)
        G.rect(R[0], 17 + o, R[1], lyR + o, S)
        G.rect(L[0], 17 + o, L[0], lyL + o, Sd)
        feet = [(L, lyL + o + 1), (R, lyR + o + 1)]
    else:  # side: legs apart while stepping
        if f == "a":
            legs = [((5, 6), 21), ((9, 10), 21)]
        elif f == "b":
            legs = [((6, 7), 21), ((8, 9), 21)]
        else:
            legs = [((6, 9), 21)]
        for (x0, x1), ly in legs:
            G.rect(x0, 17 + o, x1, ly + o, S)
        feet = [((x0, x1), ly + o + 1) for (x0, x1), ly in legs]
    # torso and arms (skin first)
    if d == "left":
        G.rect(5, 11 + o, 10, 17 + o, S)
        swing = {"a": -1, "b": 1}.get(f, 0)
        G.rect(7 + swing, 12 + o, 8 + swing, 17 + o, Sd)  # the near arm
        arms = [(7 + swing, 8 + swing)]
    else:
        G.rect(4, 11 + o, 11, 17 + o, S)
        up = f == "wave"
        G.rect(3, 12 + o, 3, 17 + o, Sd)
        if up:
            G.rect(12, 6 + o, 12, 11 + o, S)  # the waving arm, up by the head
            G.rect(13, 4 + o, 13, 6 + o, S)
        else:
            G.rect(12, 12 + o, 12, 17 + o, S)
        arms = [(3, 3), (12, 12)]
    clothes(G, C, d, f, o, feet, arms)
    head(G, C, d, o)


def clothes(G, C, d, f, o, feet, arms):
    out, top, bot, sh = C["outfit"], C["top"], C["bottom"], C["shoes"]
    side = d == "left"
    tx0, tx1 = (5, 10) if side else (4, 11)
    wave = f == "wave"

    def sleeves(c, long_):
        last = 17 if long_ else 13
        for x0, x1 in arms:
            if wave and x0 == 12:
                G.rect(12, 6 + o, 12, 11 + o if long_ else 8 + o, c)
                continue
            G.rect(x0, 12 + o, x1, last + o - (1 if long_ else 0), c)

    # shoes
    if sh:
        for (x0, x1), y in feet:
            G.rect(x0, y - 1, x1, y, sh["3"])
            if "w" in sh:
                G.put(x0, y, sh["w"])
    else:
        for (x0, x1), y in feet:
            G.rect(x0, y, x1, y, shade(C["skin"], 0.8))

    if out:  # a whole outfit
        c, w = out["3"], out.get("w", light(out["3"]))
        if out["kind"] == "vestido":
            G.rect(tx0, 11 + o, tx1, 15 + o, c)
            for i, y in enumerate(range(16, 22)):
                G.row(y + o, tx0 - 1 - i // 3, tx1 + 1 + i // 3, c)
            G.row(21 + o, tx0 - 2, tx1 + 2, w)
            G.row(11 + o, tx0 + 1, tx1 - 1, w)
            sleeves(c, True)
        else:  # smoking
            s = out.get("s", (246, 246, 244))
            G.rect(tx0, 11 + o, tx1, 17 + o, c)
            if not side and d != "up":
                G.rect(7, 11 + o, 8, 15 + o, s)
                G.put(7, 11 + o, out.get("w", c)); G.put(8, 11 + o, out.get("w", c))
            sleeves(c, True)
            for (x0, x1), y in feet:
                G.rect(x0, 18 + o, x1, y - 2, c)
        return

    if bot:
        c = bot["3"]
        k = bot["kind"]
        if k in ("falda", "plisada"):
            for i, y in enumerate(range(16, 20)):
                G.row(y + o, tx0 - (i // 2), tx1 + (i // 2), c)
            if k == "plisada":
                for x in range(tx0, tx1 + 1, 2):
                    G.put(x, 19 + o, shade(c, 0.75))
        elif k == "short":
            G.rect(tx0, 16 + o, tx1, 18 + o, c)
        else:
            G.rect(tx0, 16 + o, tx1, 17 + o, c)
            for (x0, x1), y in feet:
                G.rect(x0, 17 + o, x1, y - 2, c)
            if k == "vaquero" and "w" in bot:
                for (x0, x1), y in feet:
                    G.put(x0, 19 + o, light(c, .15))
    if top:
        c, k = top["3"], top["kind"]
        G.rect(tx0, 11 + o, tx1, 16 + o, c)
        G.rect(tx0, 11 + o, tx0, 16 + o, light(c, .12))
        if k == "tirantes":
            pass
        else:
            sleeves(c, k != "camiseta")
        if d == "down" or (d == "up" and False):
            if k == "chaqueta":
                G.rect(7, 11 + o, 8, 16 + o, top.get("w", (230, 230, 230)))
            elif k == "camisa":
                G.put(6, 11 + o, top.get("w", light(c))); G.put(9, 11 + o, top.get("w", light(c)))
            elif k == "tang":
                for y in range(12, 17, 2):
                    G.put(8, y + o, top.get("w", (232, 186, 70)))
                G.row(11 + o, 6, 9, top.get("w", (232, 186, 70)))
            elif k == "sudadera":
                G.put(6, 12 + o, top.get("w", light(c))); G.put(9, 12 + o, top.get("w", light(c)))
        if k == "leopardo":  # long and open: spots, the black top in front, the tails over the trousers
            for (x, y) in [(tx0 + 1, 12), (tx1 - 1, 13), (tx0, 15), (tx1, 16), (tx0 + 2, 18), (tx1 - 1, 19)]:
                G.put(x, y + o, shade(c, 0.35))
            for (x0, x1), _ in feet:
                G.rect(x0 if x0 < 8 else x1, 17 + o, x0 if x0 < 8 else x1, 19 + o, c)
            if d == "down":
                G.rect(7, 12 + o, 8, 14 + o, top.get("k", (32, 32, 36)))
                G.put(7, 11 + o, top.get("w", (206, 208, 216))); G.put(8, 11 + o, top.get("w", (206, 208, 216)))
        if k == "chaleco-crop":  # a green crop tee, short sleeves with an orange hem, a black vest with a metal box
            S, w, v = C["skin"], top.get("w", (236, 138, 44)), top.get("k", (34, 36, 40))
            G.rect(tx0, 15 + o, tx1, 16 + o, S)
            G.rect(tx0, 15 + o, tx0, 16 + o, shade(S, 0.9))
            for x0, x1 in arms:
                if wave and x0 == 12:
                    G.rect(12, 9 + o, 12, 11 + o, S)
                    continue
                G.rect(x0, 14 + o, x1, 17 + o, S)
                G.put(x0, 13 + o, w)
            if not wave and not side:
                G.rect(12, 15 + o, 12, 17 + o, (32, 32, 36))  # the black forearm sleeve
            if d == "up":
                G.rect(tx0 + 1, 11 + o, tx1 - 1, 13 + o, v)
            elif d == "down":
                G.rect(tx0 + 1, 12 + o, tx1 - 1, 13 + o, v)
                G.rect(7, 12 + o, 8, 13 + o, (176, 180, 188))
                G.put(7, 12 + o, (168, 196, 84))
            else:
                G.rect(tx0, 12 + o, tx1 - 1, 13 + o, v)
        if bot and bot["kind"] == "cargo-cuadros":  # the checkered belt
            for x in range(tx0, tx1 + 1):
                G.put(x, 16 + o, bot.get("w", (232, 232, 236)) if x % 2 else (24, 24, 28))
        if d == "up" and k == "sudadera":
            G.rect(5, 11 + o, 10, 12 + o, shade(c, 0.85))  # the hood


def head(G, C, d, o):
    S = C["skin"]
    # the head: 10 wide, rows 1..10
    G.rect(3, 2 + o, 12, 9 + o, S)
    G.rect(4, 1 + o, 11, 10 + o, S)
    G.row(10 + o, 5, 10, shade(S, 0.85))  # chin shadow
    e = C["eyes"]
    if d == "down":
        for x in (5, 10):
            G.put(x, 6 + o, (24, 20, 30)); G.put(x, 7 + o, e)
        G.put(4, 8 + o, (240, 150, 140)); G.put(11, 8 + o, (240, 150, 140))
    elif d == "left":
        G.put(4, 6 + o, (24, 20, 30)); G.put(4, 7 + o, e)
        G.put(3, 8 + o, (240, 150, 140))
    hair(G, C, d, o)


# ---------------- hair ----------------
FAMILY = {"corto": "short", "despeinado": "spiky", "puntas": "spiky", "lateral": "side", "melena": "bob", "flequillo": "bob",
          "largo": "long", "ondulado": "long", "rizos": "curly", "afro": "afro", "coletas": "tails", "coleta": "pony",
          "mono": "bun", "chongos": "buns", "trenza": "braid", "cresta": "mohawk", "rapado": "shaved", "wolf": "bob", "trenzas": "tails"}


def hair(G, C, d, o):
    c = C["hair"]
    hl, hd = light(c, .3), shade(c, .72)
    F = FAMILY.get(C["style"], "short")

    def cap(top=0, fringe_to=4):
        """Hair over the top of the head; in front the fringe comes down to row `fringe_to`."""
        G.row(0 + o - top, 5, 10, c)
        G.row(1 + o, 4, 11, c)
        if d == "up":
            G.rect(3, 2 + o, 12, 8 + o, c)
            G.row(9 + o, 4, 11, hd)
            G.rect(11, 3 + o, 12, 8 + o, hd)
        elif d == "left":
            G.rect(3, 2 + o, 12, fringe_to + o, c)
            G.rect(7, 4 + o, 12, 8 + o, c)  # back of the head
            G.rect(8, 9 + o, 11, 9 + o, hd)
            G.rect(11, 5 + o, 12, 8 + o, hd)
        else:
            G.rect(3, 2 + o, 12, fringe_to + o, c)
            G.rect(3, 4 + o, 3, 6 + o, c); G.rect(12, 4 + o, 12, 6 + o, c)
            G.row(fringe_to + o, 4, 11, hd)
        G.row(1 + o - top, 5, 8, hl)  # shine
        G.put(4, 2 + o, hl)

    def sides(to, wide=0):
        if d == "down":
            G.rect(3 - wide, 4 + o, 3, to + o, c); G.rect(12, 4 + o, 12 + wide, to + o, c)
            G.rect(3 - wide, to + o, 3, to + o, hd); G.rect(12, to + o, 12 + wide, to + o, hd)
        elif d == "up":
            G.rect(3 - wide, 2 + o, 12 + wide, to + o, c)
            G.row(to + o, 3 - wide, 12 + wide, hd)
        else:
            G.rect(9, 4 + o, 12 + wide, to + o, c)
            G.row(to + o, 9, 12 + wide, hd)

    if F == "shaved":
        G.rect(4, 1 + o, 11, 2 + o, hd)
        if d != "down":
            G.rect(4, 1 + o, 11, 5 + o if d == "left" else 7 + o, hd)
        return
    if F == "mohawk":
        G.rect(6, -2 + o, 9, 3 + o, c); G.row(-2 + o, 7, 8, hl)
        if d == "up":
            G.rect(6, -2 + o, 9, 8 + o, c)
        return
    if F == "afro":
        for y, (a, b) in enumerate([(5, 10), (3, 12), (2, 13), (1, 14), (1, 14), (1, 14), (2, 13)]):
            G.row(y - 3 + o, a, b, c)
        G.row(-3 + o, 6, 9, hl)
        if d == "down":
            G.rect(1, 4 + o, 2, 6 + o, c); G.rect(13, 4 + o, 14, 6 + o, c)
        elif d == "up":
            G.rect(1, 3 + o, 14, 8 + o, c)
        else:
            G.rect(7, 3 + o, 14, 8 + o, c)
        return
    if F == "spiky":
        cap(fringe_to=3)
        for x in (3, 6, 9, 12):
            G.put(x, -1 + o, c); G.put(x + 1, 0 + o, c)
        G.put(5, 4 + o, c); G.put(10, 4 + o, c)
        return
    if F == "curly":
        cap(fringe_to=3)
        for x, y in ((3, 0), (6, -1), (9, -1), (12, 0), (2, 3), (13, 3), (2, 6), (13, 6)):
            G.put(x, y + o, c); G.put(x + (1 if x < 8 else -1), y + o, hl)
        return
    if F == "side":
        cap(fringe_to=3)
        if d == "down":
            G.rect(3, 3 + o, 7, 4 + o, c); G.put(3, 5 + o, c)
        return
    cap()
    if F == "bob":
        sides(9, 1)
    elif F in ("long", "braid"):
        sides(15 if F == "long" else 9, 1)
        if F == "braid":
            bx = 2 if d == "down" else (12 if d == "left" else 7)
            for y in range(9, 16):
                G.put(bx, y + o, c if y % 2 else hl)
                G.put(bx + 1, y + o, hd if y % 2 else c)
    elif F == "tails":
        sides(6)
        if d != "left":
            for x in (1, 13):
                G.rect(x, 4 + o, x + 1, 11 + o, c); G.rect(x, 4 + o, x, 11 + o, hl if x == 1 else c)
        else:
            G.rect(12, 4 + o, 13, 11 + o, c)
    elif F == "pony":
        if d == "up":
            G.rect(7, 2 + o, 8, 13 + o, hd); G.rect(7, 9 + o, 8, 13 + o, c)
        elif d == "left":
            G.rect(12, 2 + o, 14, 3 + o, c); G.rect(13, 3 + o, 14, 11 + o, c)
    elif F == "bun":
        G.rect(6, -3 + o, 9, 0 + o, c); G.row(-3 + o, 7, 8, hl)
    elif F == "buns":
        for x in (2, 11):
            G.rect(x, -2 + o, x + 3, 1 + o, c); G.put(x + 1, -2 + o, hl)


# ---------------- the sheet ----------------
def Frame(look: dict, d: str, f: str) -> Image.Image:
    G = Grid()
    C = Colors(look)
    body(G, C, "left" if d == "right" else d, f)
    # move it down so the feet are at FEET and the hair above row 0 still fits
    Moved = Grid()
    for (x, y), c in G.p.items():
        Moved.put(x, y + 4, c)
    Moved.outline()
    return Moved.image(flip=d == "right")


def Sheet(look: dict) -> Image.Image:
    Out = Image.new("RGBA", (W * len(FRAMES), H * len(DIRS)))
    for r, d in enumerate(DIRS):
        for c, f in enumerate(FRAMES):
            if f == "wave" and d != "down":
                continue
            Out.alpha_composite(Frame(look, d, f), (c * W, r * H))
    return Out


@lru_cache(maxsize=512)
def _Png(key: tuple) -> bytes:
    Buf = io.BytesIO()
    Sheet(dict(key)).save(Buf, "PNG", optimize=True)
    return Buf.getvalue()


def Version(look: dict) -> str:
    """Changes when the look changes (so browsers fetch the new sheet)."""
    import hashlib

    return hashlib.sha1(repr(sorted((k, v) for k, v in look.items())).encode()).hexdigest()[:10]


def Png(look: dict) -> bytes:
    """The sheet as PNG (cached by look)."""
    return _Png(tuple(sorted((k, v) for k, v in look.items() if isinstance(v, (str, type(None))))))
