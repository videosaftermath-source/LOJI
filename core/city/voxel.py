"""
Voxels -> isometric pixel art (the look of LOJI's city). Used offline by core/city/sprites.py.

Each voxel is a small stamp: x+1 moves (+2, +1) pixels, y+1 moves (-2, +1), z+1 moves (0, -2). Ten voxels make one
map unit, so a sprite drawn at half size sits exactly on its plot (the map uses 10 world pixels per unit).
"""

from PIL import Image, ImageChops, ImageFilter

NIGHT_TINT = (70, 80, 140)


class Model:
    def __init__(self):
        self.v = {}  # (x, y, z) -> (rgb, glow): glow True = a light (dim by day), "keep" = lit water etc.

    def put(self, x, y, z, c, glow=False):
        self.v[(x, y, z)] = (c, glow)

    def box(self, x0, y0, z0, x1, y1, z1, c, glow=False, hollow=False):
        for x in range(x0, x1):
            for y in range(y0, y1):
                for z in range(z0, z1):
                    if hollow and x0 < x < x1 - 1 and y0 < y < y1 - 1:
                        continue
                    self.v[(x, y, z)] = (c(x, y, z) if callable(c) else c, glow)

    def clear(self, x0, y0, z0, x1, y1, z1):
        for x in range(x0, x1):
            for y in range(y0, y1):
                for z in range(z0, z1):
                    self.v.pop((x, y, z), None)

    def merge(self, other, dx=0, dy=0, dz=0):
        for (x, y, z), val in other.v.items():
            self.v[(x + dx, y + dy, z + dz)] = val


def mul(c, f):
    return tuple(max(0, min(255, int(a * f))) for a in c)


def mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


STAMP_TOP = [(1, 0), (2, 0), (0, 1), (1, 1), (2, 1), (3, 1)]
STAMP_LEFT = [(0, 2), (1, 2), (0, 3), (1, 3), (1, 4)]
STAMP_RIGHT = [(2, 2), (3, 2), (2, 3), (3, 3), (2, 4)]


def Render(m: Model, night=False, pad=3):
    """(RGBA image, anchor): anchor is the pixel of the ground corner (0, 0), on top of the z=0 layer."""
    Pts = list(m.v)
    minsx = min((x - y) * 2 for x, y, z in Pts) - pad
    maxsx = max((x - y) * 2 for x, y, z in Pts) + 4 + pad
    minsy = min((x + y) - 2 * z for x, y, z in Pts) - pad
    maxsy = max((x + y) - 2 * z for x, y, z in Pts) + 5 + pad
    W, H = maxsx - minsx, maxsy - minsy
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0)) if night else None
    px = img.load()
    gx = glow.load() if glow else None
    V = m.v
    Keys = [k for k in V if not ((k[0] + 1, k[1], k[2]) in V and (k[0], k[1] + 1, k[2]) in V and (k[0], k[1], k[2] + 1) in V)]
    Keys.sort(key=lambda k: (k[0] + k[1] + k[2], k[2]))
    for x, y, z in Keys:
        c, g = V[(x, y, z)]
        sx = (x - y) * 2 - minsx
        sy = (x + y) - 2 * z - minsy
        ao = 0.88 if (x, y, z + 1) in V else 1.0
        if g == "keep":
            f = 0.8 if night else 1.0
            top, left, right = mul(c, 1.05 * f), mul(c, 0.9 * f), mul(c, 0.75 * f)
        elif g == "neon":  # lit day and night (signs, neon strips)
            top, left, right = c, mul(c, 0.92), mul(c, 0.84)
        elif g:
            top = left = right = c if night else None
            if not night:
                top, left, right = mul(c, 0.55), mul(c, 0.5), mul(c, 0.42)
        else:
            top, left, right = mul(c, 1.08 * ao), mul(c, 0.86), mul(c, 0.66)
            if night:
                top, left, right = (mix(mul(t, 0.42), NIGHT_TINT, 0.25) for t in (top, left, right))
        for Stamp, col in ((STAMP_TOP, top), (STAMP_LEFT, left), (STAMP_RIGHT, right)):
            col = col + (255,)
            for dx, dy in Stamp:
                X, Y = sx + dx, sy + dy
                if 0 <= X < W and 0 <= Y < H:
                    px[X, Y] = col
                    if gx is not None:
                        gx[X, Y] = col if (g and g != "keep") else (0, 0, 0, 0)
    # A dark line around the silhouette.
    A = img.split()[3]
    Edge = ImageChops.subtract(A.filter(ImageFilter.MaxFilter(3)), A)
    Out = Image.new("RGBA", (W, H), (8, 8, 18, 0) if night else (22, 16, 24, 0))
    Line = Image.new("RGBA", (W, H), (8, 8, 18, 255) if night else (22, 16, 24, 255))
    Out = Image.composite(Line, Out, Edge)
    Out.alpha_composite(img)
    if night:
        Bloom = glow.filter(ImageFilter.GaussianBlur(3))
        Bloom.putalpha(Bloom.split()[3].point(lambda v: int(v * 0.8)))
        Canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        Canvas.alpha_composite(Bloom)
        Canvas.alpha_composite(Out)
        Out = Canvas
    return Out, (2 - minsx, 0 - minsy)
