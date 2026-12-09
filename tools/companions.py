"""
The companions' sprites (core/city/companions.py): web/public/pets/sheet.png and atlas.json.

Source art: the artist's free pack (only the white dog comes with its full sprite sheet) and the picture with the
rest of the designs, given to build on. Its licence lets games use and rework them, not hand them out as an asset
pack, so the source files are NOT in this repository: put them in a folder and pass it.

    python -m tools.companions <folder with designs-1.webp designs-2.webp designs-3.webp dog.png>

Each design is cut out of the picture (flat grey background), put back on its own pixel grid (the picture is an
upscale, blurry between pixels) with a small palette and a dark edge. Two sizes: "big" (the house, the shop, the
profile) and "mini" (the Plaza, next to a 16x28 avatar). The dog keeps its own idle and run frames; the others
are one drawing each, and the website makes them hop when they walk.
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "web" / "public" / "pets"

# id: (picture, box in it). The boxes are where each design sits in the artist's pictures.
DESIGNS = {
    "gato-pudding": ("designs-1.webp", (2, 81, 151, 196)), "gato-cupcake": ("designs-1.webp", (177, 79, 302, 192)),
    "conejo-macaron": ("designs-1.webp", (337, 60, 459, 192)), "zorro-fresa": ("designs-1.webp", (487, 58, 622, 196)),
    "erizo-tarta": ("designs-1.webp", (47, 322, 170, 428)), "oso-chocolate": ("designs-1.webp", (256, 311, 388, 432)),
    "hamster-bollo": ("designs-1.webp", (466, 305, 597, 427)),
    "dino": ("designs-2.webp", (91, 30, 179, 139)), "koala": ("designs-2.webp", (220, 49, 312, 147)),
    "gato-naranja": ("designs-2.webp", (349, 55, 450, 143)), "oso-miel": ("designs-2.webp", (480, 52, 561, 155)),
    "ajolote": ("designs-2.webp", (82, 176, 183, 256)), "zorro-panuelo": ("designs-2.webp", (200, 158, 312, 267)),
    "conejo-blanco": ("designs-2.webp", (352, 153, 440, 265)), "shiba": ("designs-2.webp", (481, 155, 567, 260)),
    "gata-luna": ("designs-3.webp", (51, 66, 166, 161)), "gata-rosa": ("designs-3.webp", (199, 78, 314, 173)),
    "hamster-bellota": ("designs-3.webp", (364, 86, 440, 175)), "hamster-rojo": ("designs-3.webp", (474, 85, 553, 175)),
    "conejita-rosa": ("designs-3.webp", (78, 170, 153, 295)), "zorrita-flores": ("designs-3.webp", (205, 189, 301, 293)),
    "gato-azul": ("designs-3.webp", (323, 194, 438, 295)),
}
# The first picture draws its pets bigger than the other two
ZOOM = {"designs-1.webp": 0.85}
DOG = "perrito"
DOG_SHEET = "dog.png"  # 4 columns of 128 px cells: row 0 idle, row 4 run
FACTOR = 2.54  # the pictures are the pixel art scaled ~2.54x
MINI_H = 20  # a mini pet that fills its box is ~20 px tall


# ---------------- small image tools (numpy only) ----------------
def Shift(m, dy, dx):
    out = np.zeros_like(m)
    H, W = m.shape
    out[max(dy, 0):H + min(dy, 0), max(dx, 0):W + min(dx, 0)] = m[max(-dy, 0):H + min(-dy, 0), max(-dx, 0):W + min(-dx, 0)]
    return out


def Dilate(m):
    return m | Shift(m, 1, 0) | Shift(m, -1, 0) | Shift(m, 0, 1) | Shift(m, 0, -1)


def Erode(m):
    return m & Shift(m, 1, 0) & Shift(m, -1, 0) & Shift(m, 0, 1) & Shift(m, 0, -1)


def Grow(seed, inside):
    """Everything in `inside` connected to `seed` (4-neighbours)."""
    R = seed & inside
    while True:
        N = Dilate(R) & inside
        if (N == R).all():
            return R
        R = N


def FillHoles(m):
    """Fills what the outside can't reach."""
    Border = np.zeros_like(m)
    Border[0, :] = Border[-1, :] = True
    Border[:, 0] = Border[:, -1] = True
    return ~Grow(Border, ~m)


def Biggest(m):
    """The biggest connected piece (drops bits of a label or a watermark)."""
    Left, Best = m.copy(), None
    while Left.any():
        y, x = np.argwhere(Left)[0]
        Seed = np.zeros_like(m)
        Seed[y, x] = True
        Piece = Grow(Seed, Left)
        Left &= ~Piece
        if Best is None or Piece.sum() > Best.sum():
            Best = Piece
    return Best if Best is not None else m


def KMeans(P, k, iters=20, seed=0):
    """A small, deterministic k-means: (centres, label of each point)."""
    rng = np.random.default_rng(seed)
    C = [P[rng.integers(len(P))]]
    for _ in range(1, k):  # k-means++ start
        D = np.min([((P - c) ** 2).sum(1) for c in C], 0)
        C.append(P[rng.choice(len(P), p=D / D.sum())] if D.sum() else P[rng.integers(len(P))])
    C = np.array(C, float)
    for _ in range(iters):
        L = np.argmin(((P[:, None] - C[None]) ** 2).sum(2), 1)
        for j in range(k):
            if (L == j).any():
                C[j] = P[L == j].mean(0)
    return C.round().astype(np.uint8), L


def Palette(out, keep, colours):
    P = out[keep][:, :3].astype(float)
    if len(P) > colours:
        C, L = KMeans(P, colours)
        out[keep, :3] = C[L]
    return out


def DarkEdge(img):
    """Darkens the light pixels on the silhouette's edge towards the darkest colour, so the shape reads."""
    a = np.array(img).astype(float)
    m = a[:, :, 3] > 0
    if not m.any():
        return img
    Lum = a[:, :, :3].sum(2)
    Dark = a[m][:, :3][np.argmin(Lum[m])]
    Edge = m & ~Erode(m)
    Light = Edge & (Lum > Dark.sum() + 120)
    a[Light, :3] = a[Light, :3] * 0.4 + Dark * 0.6
    return Image.fromarray(a.astype(np.uint8))


def Trim(img):
    B = img.getbbox()
    return img.crop(B) if B else img


# ---------------- from the pictures ----------------
def Cutout(picture: Image.Image, box, pad=4):
    x0, y0, x1, y1 = box
    c = np.array(picture.convert("RGBA").crop((x0 - pad, y0 - pad, x1 + pad, y1 + pad))).astype(float)
    Opaque = c[:, :, 3] > 200
    Vals, Counts = np.unique(c[Opaque][:, :3].astype(int), axis=0, return_counts=True)
    Bg = Vals[Counts.argmax()]
    m = (np.abs(c[:, :, :3] - Bg).sum(2) > 34) & Opaque
    m = Erode(Dilate(m))
    return c[:, :, :3], Biggest(FillHoles(m))


def Regrid(rgb, mask, factor, colours=20):
    """Back to the pixel grid: one pixel per cell, from the middle of the cell (its edges are blurred)."""
    H, W = mask.shape
    w, h = max(1, round(W / factor)), max(1, round(H / factor))
    out = np.zeros((h, w, 4), np.uint8)
    keep = np.zeros((h, w), bool)
    for j in range(h):
        ys, ye = int(j * H / h), max(int((j + 1) * H / h), int(j * H / h) + 1)
        cy = (ys + ye) // 2
        for i in range(w):
            xs, xe = int(i * W / w), max(int((i + 1) * W / w), int(i * W / w) + 1)
            if mask[ys:ye, xs:xe].mean() < 0.5:
                continue
            cx = (xs + xe) // 2
            sm = mask[max(ys, cy - 1):cy + 2, max(xs, cx - 1):cx + 2]
            sub = rgb[max(ys, cy - 1):cy + 2, max(xs, cx - 1):cx + 2]
            out[j, i, :3] = sub[sm].mean(0) if sm.any() else rgb[ys:ye, xs:xe][mask[ys:ye, xs:xe]].mean(0)
            out[j, i, 3] = 255
            keep[j, i] = True
    return Trim(DarkEdge(Image.fromarray(Palette(out, keep, colours))))


def Small(rgb, mask, height, colours=14):
    """A tiny version: the cut-out averaged down (premultiplied, so the background never bleeds in)."""
    H, W = mask.shape
    w = max(1, round(W * height / H))
    Pre = Image.fromarray(np.dstack([(rgb * mask[..., None]).clip(0, 255).astype(np.uint8), (mask * 255).astype(np.uint8)]), "RGBA")
    s = np.array(Pre.resize((w, height), Image.BOX)).astype(float)
    al = s[:, :, 3] / 255
    keep = al > 0.42
    out = np.zeros((height, w, 4), np.uint8)
    out[keep, :3] = (s[keep][:, :3] / al[keep][:, None]).clip(0, 255)
    out[keep, 3] = 255
    return Trim(DarkEdge(Image.fromarray(Palette(out, keep, colours))))


def FromSheet(sheet: Image.Image, row: int, frames: int, size: int = 128):
    return [sheet.crop((c * size, row * size, (c + 1) * size, (row + 1) * size)) for c in range(frames)]


def SheetFrame(frame: Image.Image, scale: float, colours: int):
    """A dog frame, at `scale` of its 128 px cell (the sheet is its pixel art at 2x)."""
    a = np.array(frame.convert("RGBA")).astype(float)
    m = a[:, :, 3] > 127
    return a[:, :, :3], m


def Build(src: Path) -> tuple[Image.Image, dict]:
    Pics = {}
    Parts = {}  # id: {"big": {"idle": [img], "walk": [img]}, "mini": {...}}
    for Id, (File, Box) in DESIGNS.items():
        if File not in Pics:
            Pics[File] = Image.open(src / File)
        rgb, m = Cutout(Pics[File], Box)
        Big = Regrid(rgb, m, FACTOR)
        Mini = Small(rgb, m, max(10, round(MINI_H * (Box[3] - Box[1]) / 105 * ZOOM.get(File, 1.0))))
        Parts[Id] = {"big": {"idle": [Big], "walk": [Big]}, "mini": {"idle": [Mini], "walk": [Mini]}}

    # The dog: its own frames, all frames trimmed to one box so they don't jump
    Sheet = Image.open(src / DOG_SHEET).convert("RGBA")
    Dog = {"big": {}, "mini": {}}
    Rows = {"idle": FromSheet(Sheet, 0, 4), "walk": FromSheet(Sheet, 4, 4)}
    Union = None
    for Frames in Rows.values():
        for F in Frames:
            B = F.getbbox()
            Union = B if Union is None else (min(Union[0], B[0]), min(Union[1], B[1]), max(Union[2], B[2]), max(Union[3], B[3]))
    for Name, Frames in Rows.items():
        Dog["big"][Name], Dog["mini"][Name] = [], []
        for F in Frames:
            F = F.crop(Union)
            rgb, m = SheetFrame(F, 0.5, 20)
            # cut with the same box for every frame: keep empty columns, so the feet don't slide
            Big = Image.fromarray(np.array(Regrid_keep(rgb, m, 2.0, 20)))
            Dog["big"][Name].append(Big)
            Dog["mini"][Name].append(Small_keep(rgb, m, round(MINI_H * 0.95)))
    Parts[DOG] = Dog

    # Pack: one row per pet, big frames then mini frames
    Atlas = {"v": 1, "pets": {}}
    Gap = 2
    Rows_ = []
    for Id, P in Parts.items():
        Row, Seen = [], set()
        for Size in ("big", "mini"):
            for Anim in ("idle", "walk"):
                for img in P[Size][Anim]:
                    Row.append((Size, Anim, img, id(img) in Seen))  # one drawing for both: stored once
                    Seen.add(id(img))
        Rows_.append((Id, Row))
    W = max(sum(i.width + Gap for _, _, i, d in Row if not d) for _, Row in Rows_)
    H = sum(max(i.height for _, _, i, _ in Row) + Gap for _, Row in Rows_)
    Out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    y = 0
    for Id, Row in Rows_:
        x = 0
        Entry = {"big": {"idle": [], "walk": []}, "mini": {"idle": [], "walk": []}}
        At = {}
        for Size, Anim, img, Dup in Row:
            if not Dup:
                Out.alpha_composite(img, (x, y))
                At[id(img)] = [x, y, img.width, img.height]
                x += img.width + Gap
            Entry[Size][Anim].append(At[id(img)])
        Atlas["pets"][Id] = Entry
        y += max(i.height for _, _, i, _ in Row) + Gap
    return Out, Atlas


def Regrid_keep(rgb, mask, factor, colours):
    """Like Regrid, but without trimming (frames of one animation share a box)."""
    H, W = mask.shape
    w, h = round(W / factor), round(H / factor)
    Pre = np.zeros((h, w, 4), np.uint8)
    keep = np.zeros((h, w), bool)
    for j in range(h):
        for i in range(w):
            ys, xs = int(j * factor), int(i * factor)
            cell = mask[ys:ys + int(factor), xs:xs + int(factor)]
            if cell.mean() < 0.5:
                continue
            sub = rgb[ys:ys + int(factor), xs:xs + int(factor)][cell]
            Pre[j, i, :3] = sub.mean(0)
            Pre[j, i, 3] = 255
            keep[j, i] = True
    return Image.fromarray(Palette(Pre, keep, colours))


def Small_keep(rgb, mask, height, colours=14):
    H, W = mask.shape
    w = max(1, round(W * height / H))
    Pre = Image.fromarray(np.dstack([(rgb * mask[..., None]).clip(0, 255).astype(np.uint8), (mask * 255).astype(np.uint8)]), "RGBA")
    s = np.array(Pre.resize((w, height), Image.BOX)).astype(float)
    al = s[:, :, 3] / 255
    keep = al > 0.42
    out = np.zeros((height, w, 4), np.uint8)
    out[keep, :3] = (s[keep][:, :3] / al[keep][:, None]).clip(0, 255)
    out[keep, 3] = 255
    return DarkEdge(Image.fromarray(Palette(out, keep, colours)))


def Save(src: Path):
    Sheet, Atlas = Build(src)
    OUT.mkdir(parents=True, exist_ok=True)
    Sheet.save(OUT / "sheet.png", optimize=True)
    (OUT / "atlas.json").write_text(json.dumps(Atlas, separators=(",", ":")))
    return Sheet, Atlas


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    S, A = Save(Path(sys.argv[1]))
    print(f"{OUT / 'sheet.png'}: {S.size[0]}x{S.size[1]}, {len(A['pets'])} pets")
