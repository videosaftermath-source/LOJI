"""
A picture of a house as the website draws it (web/src/pages/city/room.js): the room, its furniture from the back to
the front and the people inside standing among it. For /casa in Discord.
"""

import io
import math
import json
import os

from PIL import Image, ImageEnhance

from core.city import avatar as AV
from core.city import furniture as F

HOME_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "web", "public", "city", "home")
TILE = 8
BG = (18, 15, 22)
_SHEETS = {}


def Sheets() -> tuple[dict, Image.Image, Image.Image]:
    if not _SHEETS:
        with open(os.path.join(HOME_DIR, "atlas.json")) as f:
            _SHEETS["atlas"] = json.load(f)["sprites"]
        for K in ("day", "night"):
            _SHEETS[K] = Image.open(os.path.join(HOME_DIR, f"{K}.png")).convert("RGBA")
    return _SHEETS["atlas"], _SHEETS["day"], _SHEETS["night"]


def vox(x, y, z=0):
    return 2 * (x - y), x + y - 2 * z


def Footprint(item: str, rot) -> tuple[int, int]:
    w, d = F.CATALOG[item][3]
    return (d, w) if isinstance(rot, int) and rot % 2 else (w, d)


def Place(atlas: dict, p: dict):
    """(sprite, x, y, depth) of a placed piece, like place() in room.js."""
    if p.get("item") not in F.CATALOG or p.get("x") is None:
        return None
    p = {**p, "rot": p["rot"] % 2 if isinstance(p["rot"], int) else p["rot"]}
    S = atlas.get(f"item:{p['item']}:{p['rot']}")
    if not S:
        return None
    Kind = F.CATALOG[p["item"]][2]
    if Kind == "wall":
        ox, oy = (p["x"] * TILE, 0) if p["rot"] == "y" else (0, p["x"] * TILE)
        Depth = -1000 + p["x"]
    else:
        ox, oy = p["x"] * TILE, p["y"] * TILE
        w, d = Footprint(p["item"], p["rot"])
        Depth = (-500 if Kind == "rug" else 0) + p["x"] + p["y"] + w + d
    wx, wy = vox(ox, oy)
    return S, wx - S[4], wy - S[5], Depth


def Spots(w: int, d: int, items: list, n: int) -> list[tuple[int, int]]:
    """n free floor tiles for people, like freeSpots() in room.js: away from furniture if there's room, the middle
    first, and in pairs mirrored around the middle."""
    Taken = set()
    for p in items:
        if p.get("item") in F.CATALOG and F.CATALOG[p["item"]][2] not in ("rug", "wall") and p.get("x") is not None:
            fw, fd = Footprint(p["item"], p["rot"])
            Taken |= {(p["x"] + i, p["y"] + j) for i in range(fw) for j in range(fd)}
    cx, cy = (w - 1) / 2, (d - 1) / 2

    def Free(t):
        return 0 <= t[0] < w and 0 <= t[1] < d and t not in Taken

    def Crowded(t):
        return int(any((t[0] + i, t[1] + j) in Taken for i in (-1, 0, 1) for j in (-1, 0, 1)))

    def Dist(t):
        return ((t[0] - cx) ** 2 + (t[1] - cy - 0.5) ** 2) ** 0.5

    Tiles = sorted((t for t in ((x, y) for x in range(w) for y in range(d)) if Free(t)), key=lambda t: (Crowded(t), Dist(t), t[0]))
    Out = []

    def Apart(t, also=()):
        return not any(abs(x - y - (t[0] - t[1])) < 2 for x, y in [*Out, *also])

    def Mirror(t):  # the same tile on the other side of the middle (rounds like JS)
        return math.floor(cx + (t[1] - cy) + 0.5), math.floor(cy + (t[0] - cx) + 0.5)

    def Good(t):
        return Free(t) and t not in Out and not Crowded(t)

    while len(Out) < n:
        if len(Out) + 1 < n:  # a pair: two good tiles mirrored around the middle
            T = next((t for t in Tiles if t not in Out and Apart(t) and Good(Mirror(t)) and Mirror(t) != t
                      and Apart(Mirror(t), [t])), None)
            if T:
                Out += [T, Mirror(T)]
                continue
        T = next((t for t in Tiles if t not in Out and Apart(t)), None) or next((t for t in Tiles if t not in Out), None)
        if T is None:
            break
        Out.append(T)
    return Out + [(0, 0)] * (n - len(Out))


def Draw(kind: str, items: list, looks: list, night: bool = False, scale: int = 3) -> bytes:
    """PNG of the room `kind` with its placed `items` ({item, x, y, rot}) and people (a list of looks)."""
    Atlas, Day, Night_ = Sheets()
    Sheet = Night_ if night else Day
    R = Atlas[f"room:{kind}"]
    Room = F.ROOMS[kind]
    Pad, Top = 10, 34  # room for heads above the back walls
    W, H = R[2] + 2 * Pad, R[3] + Pad + Top
    Ox, Oy = R[4] + Pad, R[5] + Top  # where the room's corner (voxel 0, 0, 0) lands
    Out = Image.new("RGBA", (W, H), BG + (255,))

    def Blit(S, x, y):
        Out.alpha_composite(Sheet.crop((S[0], S[1], S[0] + S[2], S[1] + S[3])), (round(x + Ox), round(y + Oy)))

    Blit(R, -R[4], -R[5])
    Layer = []
    for p in items:
        P = Place(Atlas, p)
        if P:
            Layer.append((P[3], 0, P))
    for (x, y), Look in zip(Spots(Room["w"], Room["d"], items, len(looks)), looks):
        Layer.append((x + y + 1.5, 1, ((x, y), Look)))
    for _, What, Thing in sorted(Layer, key=lambda L: L[0]):
        if What == 0:
            S, x, y, _ = Thing
            Blit(S, x, y)
            continue
        (x, y), Look = Thing
        try:
            Sprite = AV.Draw(Look)
        except Exception:
            continue  # a look from an older version: leave them out rather than fail
        if night:
            Sprite = ImageEnhance.Color(ImageEnhance.Brightness(Sprite).enhance(0.82)).enhance(0.9)
        fx, fy = vox((x + 0.5) * TILE, (y + 0.5) * TILE)
        Out.alpha_composite(Sprite, (round(fx - AV.FEET[0] + Ox), round(fy + 1 - AV.FEET[1] + Oy)))
    Out = Out.resize((W * scale, H * scale), Image.NEAREST)
    Buf = io.BytesIO()
    Out.convert("RGB").save(Buf, "PNG", optimize=True)
    return Buf.getvalue()
