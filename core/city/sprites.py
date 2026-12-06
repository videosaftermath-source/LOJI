"""
The city's sprites: every building variant drawn once, day and night, packed into two sheets for the website
(web/public/city) that the Discord picture reuses. Run `python -m core.city.sprites` after changing core/city/kit.py.

Which sprite a plot shows depends only on its id, so the website and Discord always agree.
"""

import json
import os
import zlib

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
OUT = os.path.join(ROOT, "web", "public", "city")
SCALE = 0.5  # sprite pixels -> map world pixels (10 voxels per map unit, 10 world pixels per unit)

VARIANTS = {"hutongs": 8, "gulou": 5, "sanlitun": 5, "house": 10, "block": 5, "tower": 3}
LOT_SIZES = {"hutongs": 31, "gulou": 27, "sanlitun": 38, "xicheng": 25, "dongcheng": 25, "fengtai": 25, "guomao": 25}


def Pick(plot_id: str, n: int, salt: str = "") -> int:
    return zlib.crc32((salt + plot_id).encode()) % n


def SpriteFor(plot: dict, owned: bool) -> str:
    """The sprite a plot shows: a building if it has an owner, otherwise its empty lot."""
    B = plot["barrio"]
    if not owned:
        return f"lot-{LOT_SIZES[B]}"
    if B in ("hutongs", "gulou", "sanlitun"):
        return f"{B}-{Pick(plot['id'], VARIANTS[B])}"
    if Pick(plot["id"], 3, "kind") == 0:
        return f"block-{Pick(plot['id'], VARIANTS['block'])}"
    return f"house-{Pick(plot['id'], VARIANTS['house'])}"


def TowerSprite(i: int) -> str:
    return f"tower-{i % VARIANTS['tower']}"


def Landmarks() -> list[dict]:
    """The big sprites that aren't plots, with the map rectangle each one stands on (for drawing order)."""
    from core.city import plan as P

    Out = [{"sprite": "palace", "rect": P.MOAT}, {"sprite": "council", "rect": P.LAKE},
           {"sprite": "park", "rect": P.PARK}, {"sprite": "plaza", "rect": P.SQUARE}]
    Out += [{"sprite": TowerSprite(i), "rect": (x, y, 3.0, 3.0), "tower": i} for i, (x, y) in enumerate(P.TOWERS)]
    return Out


def Models():
    from core.city import kit

    Out = {}
    for i in range(VARIANTS["hutongs"]):
        Out[f"hutongs-{i}"] = kit.siheyuan(100 + i, 31)
    for i in range(VARIANTS["gulou"]):
        Out[f"gulou-{i}"] = kit.neon(200 + i, 27)
    for i in range(VARIANTS["sanlitun"]):
        Out[f"sanlitun-{i}"] = kit.villa(300 + i, 38)
    for i in range(VARIANTS["house"]):
        Out[f"house-{i}"] = kit.house(400 + i, 25)
    for i in range(VARIANTS["block"]):
        Out[f"block-{i}"] = kit.block(500 + i, 25)
    for i in range(VARIANTS["tower"]):
        Out[f"tower-{i}"] = kit.tower(600 + i)
    for F in sorted(set(LOT_SIZES.values())):
        Out[f"lot-{F}"] = kit.lot(F)
    Out["palace"] = kit.palace()
    Out["council"] = kit.council()
    Out["park"] = kit.park()
    Out["plaza"] = kit.plaza()
    return Out


def Pack(sizes: dict, width=2048) -> dict:
    """Shelf packing: name -> (x, y)."""
    Pos, x, y, row = {}, 0, 0, 0
    for Name in sorted(sizes, key=lambda n: -sizes[n][1]):
        w, h = sizes[Name]
        if x + w > width:
            x, y, row = 0, y + row + 1, 0
        Pos[Name] = (x, y)
        x += w + 1
        row = max(row, h)
    return Pos, y + row + 1


def Build(out: str = OUT):
    from PIL import Image

    from core.city.voxel import Render

    Day, Night, Anchor = {}, {}, {}
    for Name, M in Models().items():
        Day[Name], Anchor[Name] = Render(M, False)
        Night[Name], _ = Render(M, True)
    Sizes = {N: I.size for N, I in Day.items()}
    Pos, H = Pack(Sizes)
    W = max(Pos[N][0] + Sizes[N][0] for N in Pos)
    os.makedirs(out, exist_ok=True)
    for Kind, Images in (("day", Day), ("night", Night)):
        Sheet = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for N, I in Images.items():
            Sheet.paste(I, Pos[N])
        Sheet.save(os.path.join(out, f"{Kind}.png"), optimize=True)
    Atlas = {"scale": SCALE, "sprites": {N: [*Pos[N], *Sizes[N], *Anchor[N]] for N in Pos}}
    with open(os.path.join(out, "atlas.json"), "w") as f:
        json.dump(Atlas, f, separators=(",", ":"))
    return Atlas


_atlas = None


def Atlas() -> dict:
    global _atlas
    if _atlas is None:
        with open(os.path.join(OUT, "atlas.json")) as f:
            _atlas = json.load(f)
    return _atlas


if __name__ == "__main__":
    A = Build()
    print(f"{len(A['sprites'])} sprites -> {OUT}")
