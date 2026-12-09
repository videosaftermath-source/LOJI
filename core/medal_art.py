"""
The medals (core/medals.py), drawn pixel by pixel (our own designs): a 24x24 disc with a bronze, silver or gold rim,
LOJI's red inside and a 12x12 symbol in the middle. Light comes from the top left, like the rest of the city.
Booster is a pink diamond with no disc. One row per medal, one column per tier, into web/public/medals/sheet.png and
atlas.json ({"size": 24, "medals": {id: [[x, y], ...]}}). Run: python -m core.medal_art
"""

import hashlib
import json
import math
from pathlib import Path

from PIL import Image

S = 24
OUT = Path(__file__).resolve().parents[1] / "web" / "public" / "medals"

TIERS = [  # rim (light, mid, dark)
    ((240, 178, 120), (184, 110, 58), (112, 62, 30)),  # bronze
    ((245, 246, 250), (182, 188, 200), (104, 110, 124)),  # silver
    ((255, 236, 150), (242, 193, 78), (150, 100, 24)),  # gold
]
FIELD = ((150, 22, 30), (112, 14, 22), (78, 8, 16))  # light, mid, dark
INK = {"#": (255, 242, 222), "+": (226, 196, 160), "o": (255, 214, 92), "r": (220, 60, 70), "b": (120, 170, 230),
       "k": (40, 24, 28), "g": (120, 200, 110)}

# 12x12 symbols. "#" cream, "+" its shade, other letters are colours from INK, "." empty.
SYMBOLS = {
    "charlatan": [  # a speech bubble with dots
        "............",
        ".#########..",
        "###########.",
        "###########+",
        "##k##k##k##+",
        "###########+",
        "###########+",
        ".+########+.",
        "...##+++++..",
        "..##+.......",
        ".#+.........",
        "............",
    ],
    "veterano": [  # an hourglass
        ".##########.",
        "..+######+..",
        "..#oooooo#..",
        "...#oooo#...",
        "....#oo#....",
        ".....##.....",
        ".....##.....",
        "....#..#....",
        "...#.oo.#...",
        "..#oooooo#..",
        "..+######+..",
        ".##########.",
    ],
    "escalador": [  # a mountain with a flag on top
        "......#r....",
        "......#rr...",
        "......#.....",
        ".....###....",
        "....##+##...",
        "...##+++##..",
        "...#+++++#..",
        "..##+++++##.",
        ".##+++++++##",
        ".#+++++++++#",
        "############",
        "............",
    ],
    "querido": [  # a heart
        "............",
        "..rr....rr..",
        ".r##r..rr+r.",
        "r####rrrrr+r",
        "r##rrrrrrr+r",
        "rrrrrrrrrr+r",
        ".rrrrrrrr+r.",
        "..rrrrrr+r..",
        "...rrrr+r...",
        "....rr+r....",
        ".....rr.....",
        "............",
    ],
    "madrugador": [  # the sun rising over the roofs
        ".....o......",
        ".o...o...o..",
        "..o.....o...",
        "....ooo.....",
        "...ooooo....",
        "o.ooooooo.o.",
        "..ooooooo...",
        "############",
        "+##########+",
        "..++++++++..",
        "....++++....",
        "............",
    ],
    "fiestero": [  # a paper lantern
        "....####....",
        ".....oo.....",
        "..rrrrrrrr..",
        ".rrorrrrorr.",
        "rrrorrrrorrr",
        "rrrorrrrorrr",
        "rrrorrrrorrr",
        "rrrorrrrorrr",
        ".rrorrrrorr.",
        "..rrrrrrrr..",
        "....####....",
        ".....oo.....",
    ],
    "moda": [  # a T-shirt
        "............",
        "..###..###..",
        ".#####b#####",
        "###########+",
        "###########+",
        ".+.######.+.",
        "...######+..",
        "...######+..",
        "...######+..",
        "...######+..",
        "...++++++...",
        "............",
    ],
    "vecino": [  # a little house
        ".....##.....",
        "....####....",
        "...##++##...",
        "..##++++##..",
        ".##++++++##.",
        "############",
        ".#########+.",
        ".#ob##ok##+.",
        ".#bb##kk##+.",
        ".#####kk##+.",
        ".#####kk##+.",
        "............",
    ],
    "pescador": [  # a fish
        "............",
        "............",
        "....####....",
        "..########.#",
        ".#k########+",
        "###########.",
        ".#########+.",
        "..+######++#",
        "....++++...+",
        "............",
        "............",
        "............",
    ],
    "coleccionista": [  # a gacha capsule: gold top, cream bottom
        "............",
        "....oooo....",
        "..oooooooo..",
        ".oo##ooooo+.",
        ".o##oooooo+.",
        ".oooooooooo+",
        ".kkkkkkkkkk.",
        ".##########+",
        ".#########++",
        "..#######++.",
        "....++++....",
        "............",
    ],
    "tahur": [  # a die showing five
        "............",
        ".#########+.",
        ".#########++",
        ".#kk###kk#++",
        ".#kk###kk#++",
        ".####kk###++",
        ".####kk###++",
        ".#kk###kk#++",
        ".#kk###kk#++",
        ".#########++",
        "..+++++++++.",
        "............",
    ],
    "maquinista": [  # a mine cart on its rails
        "............",
        "..o.oo.oo...",
        ".oooooooooo.",
        "############",
        ".#++++++++#.",
        ".#++++++++#.",
        "..########..",
        "..##....##..",
        ".#kk#..#kk#.",
        "..##....##..",
        "oooooooooooo",
        "+..+..+..+..",
    ],
    "chef": [  # a bowl of ramen with chopsticks
        "........#..#",
        ".......#..#.",
        "......#..#..",
        ".....#..#...",
        "..oooo#o#oo.",
        ".##########.",
        ".#r########.",
        "..########..",
        "..+######+..",
        "...++++++...",
        "....####....",
        "............",
    ],
    "paseante": [  # two footprints
        "......###...",
        ".....#####..",
        ".....#####..",
        "......###+..",
        ".###........",
        "#####.###...",
        "#####.+++...",
        ".###+.......",
        "............",
        ".###........",
        ".+++........",
        "............",
    ],
}

GEM = [  # the booster diamond, 24x24: p light, m mid, d dark, w shine
    "........................",
    "........................",
    "........................",
    "........................",
    "......dddddddddddd......",
    ".....dwpppmmmmpppmd.....",
    "....dwppppmmmmppppmd....",
    "...dwpppppmmmmpppppmd...",
    "..ddddddddddddddddddddd.",
    "..dpppppppmmmmmmmmmmmd..",
    "...dpppppppmmmmmmmmmd...",
    "....dpppppppmmmmmmmd....",
    ".....dpppppppmmmmmd.....",
    "......dpppppppmmmd......",
    ".......dpppppppmd.......",
    "........dppppppd........",
    ".........dppppd.........",
    "..........dppd..........",
    "...........dd...........",
    "........................",
    "........................",
    "........................",
    "........................",
    "........................",
]
GEM_INK = {"p": (255, 128, 214), "m": (214, 74, 190), "d": (120, 30, 120), "w": (255, 226, 248)}


def Disc(tier: int) -> Image.Image:
    """The medal without its symbol."""
    Light, Mid, Dark = TIERS[tier]
    Img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    Px = Img.load()
    C = (S - 1) / 2
    for y in range(S):
        for x in range(S):
            D = math.hypot(x - C, y - C)
            if D > 11.6:
                continue
            Lit = (x + y) / (2 * (S - 1))  # 0 at the top left, 1 at the bottom right
            if D > 9.6:  # the rim
                Px[x, y] = (*(Light if Lit < 0.38 else Mid if Lit < 0.66 else Dark), 255)
            elif D > 8.8:  # a thin dark line inside it
                Px[x, y] = (*Dark, 255)
            else:
                Px[x, y] = (*(FIELD[0] if Lit < 0.4 else FIELD[1] if Lit < 0.65 else FIELD[2]), 255)
    if tier == 2:  # gold shines a little more
        for x, y in ((6, 3), (5, 4), (4, 5), (3, 7)):
            Px[x, y] = (255, 252, 220, 255)
    return Img


def Symbol(img: Image.Image, rows: list[str]):
    Px = img.load()
    for y, Row in enumerate(rows):
        for x, Ch in enumerate(Row):
            if Ch in INK:
                Px[6 + x, 6 + y] = (*INK[Ch], 255)


def Medal(medal: str, tier: int) -> Image.Image:
    if medal == "booster":
        Img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        Px = Img.load()
        for y, Row in enumerate(GEM):
            for x, Ch in enumerate(Row):
                if Ch in GEM_INK:
                    Px[x, y] = (*GEM_INK[Ch], 255)
        return Img
    Img = Disc(tier)
    Symbol(Img, SYMBOLS[medal])
    return Img


def Build() -> tuple[Image.Image, dict]:
    from core.medals import MEDALS

    Sheet = Image.new("RGBA", (S * 3, S * len(MEDALS)), (0, 0, 0, 0))
    Atlas = {}
    for Row, M in enumerate(MEDALS):
        Atlas[M["id"]] = []
        for T in range(len(M["tiers"])):
            Sheet.paste(Medal(M["id"], T), (T * S, Row * S))
            Atlas[M["id"]].append([T * S, Row * S])
    return Sheet, Atlas


def Icon(medal: str, tier: int, size: int) -> Image.Image:
    """One medal at `size` pixels (nearest neighbour, for the Discord cards)."""
    return Medal(medal, tier).resize((size, size), Image.NEAREST)


def Save():
    Sheet, Atlas = Build()
    OUT.mkdir(parents=True, exist_ok=True)
    Sheet.save(OUT / "sheet.png", optimize=True)
    Hash = hashlib.sha1((OUT / "sheet.png").read_bytes()).hexdigest()[:10]
    (OUT / "atlas.json").write_text(json.dumps({"size": S, "v": Hash, "medals": Atlas}, separators=(",", ":")))


if __name__ == "__main__":
    Save()
