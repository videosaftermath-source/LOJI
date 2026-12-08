"""Xiao Yue (小月), the city's guide: her portraits for the web, from Sutemo's "Female Character Sprite" PSD.

The PSD isn't in the repo (its licence lets us use it, not hand it out): download it and pass its path.
    python3 tools/xiaoyue.py "Female Sprite by Sutemo.psd"
Writes web/public/npc/xiaoyue/<mood>.webp: twin tails, her pajama dyed red and gold (paw prints and all), a flower.
"""
import sys
from pathlib import Path

from PIL import Image
from psd_tools import PSDImage

OUT = Path(__file__).resolve().parent.parent / "web/public/npc/xiaoyue"
MOODS = {"alegre": "Delighted", "sonrisa": "Smile", "normal": "normal", "sorpresa": "Shocked", "risa": "Laugh", "dulce": "Smile 2"}
CROP = (120, 110, 900, 1145)  # from the knees up
HEIGHT = 600
RED = [(60, 10, 18), (100, 18, 28), (146, 28, 36), (186, 42, 46), (220, 74, 66), (240, 120, 100)]
GOLD = [(150, 104, 36), (214, 166, 70), (250, 214, 120)]


def Main(psd):
    P = PSDImage.open(psd)

    def Find(path):
        Cur = P
        for Name in path:
            Cur = [x for x in Cur if x.name.strip() == Name][0]
        return Cur

    def Layer(path):
        L = Find(path)
        Canvas = Image.new("RGBA", P.size)
        Im = L.topil()
        if Im:
            Canvas.alpha_composite(Im.convert("RGBA"), (L.left, L.top))
        return Canvas

    Base = Image.new("RGBA", P.size)
    for Path_ in (["Hair behind", "Twin Tail", "dark"], ["Base Body"], ["Blush", "1"]):
        Base.alpha_composite(Layer(Path_))
    # the pajama in the city's colours: its shading becomes red, its light bits (trim, paws) gold
    C = Layer(["Costume", "Pajama"])
    Px = C.load()
    for y in range(C.height):
        for x in range(C.width):
            r, g, b, a = Px[x, y]
            if not a:
                continue
            L = (r * 299 + g * 587 + b * 114) / 1000
            if L > 200 and max(r, g, b) - min(r, g, b) < 40:
                Px[x, y] = (GOLD[2] if L > 235 else GOLD[1]) + (a,)
            else:
                Px[x, y] = RED[min(5, max(0, int(L / 40)))] + (a,)
    Base.alpha_composite(C)
    Base.alpha_composite(Layer(["Hair front", "Twin tail / Short Hair", "Dark"]))
    Flower = Layer(["Accessories", "Flower"])
    OUT.mkdir(parents=True, exist_ok=True)
    for Mood, Expr in MOODS.items():
        Im = Base.copy()
        Im.alpha_composite(Layer(["Expression", Expr]))
        Im.alpha_composite(Flower)
        Im = Im.crop(CROP)
        Im = Im.resize((round(Im.width * HEIGHT / Im.height), HEIGHT), Image.LANCZOS)
        Im.save(OUT / f"{Mood}.webp", quality=90, method=6)
        print(OUT / f"{Mood}.webp")


if __name__ == "__main__":
    Main(sys.argv[1])
