"""
Staff access cards (/credencial): a coloured card per access level, drawn like a photo of a real printed card on
a dark mat. Level 1-5 show the server's emblem and name, a decorative QR, the holder's post ("MODERADOR"), the
holder's name and ID and the level number. The Omni card (the owner's) is plain purple with an embossed
chrysanthemum and a chip.

Pure drawing (PIL, no Discord) so it can be tested.
"""

import io
import math
import random
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
W, H, RADIUS = 1012, 638, 40
PAD = 70  # dark mat around the card

# level -> (card colour, dark text?)
COLORS = {
    1: ((118, 168, 226), False),
    2: ((240, 214, 62), False),
    3: ((244, 158, 48), False),
    4: ((38, 94, 198), True),
    5: ((214, 44, 44), True),
}
OMNI = (92, 38, 158)


def Font(name: str, size: int, weight: int | None = None):
    F = ImageFont.truetype(str(FONTS / name), size)
    if weight:
        try:
            F.set_variation_by_axes([weight])
        except Exception:
            pass
    return F


def CleanTitle(role_name: str) -> str:
    """'ᗢ﹒🐲﹕Kanbu-Bugyō﹐⺌' -> 'KANBU-BUGYŌ': Latin letters, digits, spaces and dashes only, upper case,
    without the one-letter leftovers of decorations at the ends ('l┃⛩﹒Real…' -> 'REAL…')."""
    def Keep(C):
        return C.isdigit() or C in " -'" or (C.isalpha() and unicodedata.name(C, "").startswith("LATIN"))
    Text = "".join(C if Keep(C) else " " for C in role_name)
    Words = Text.split()
    while len(Words) > 1 and len(Words[0]) == 1:
        Words.pop(0)
    while len(Words) > 1 and len(Words[-1]) == 1:
        Words.pop()
    return " ".join(Words).strip(" -'").upper() or "STAFF"


def CardId(user_id: int) -> str:
    S = str(user_id)
    return f"SOT-{S[-8:-4]}-{S[-4:]}"


def _qr(seed: int, n: int = 21, px: int = 8) -> Image.Image:
    R = random.Random(seed)
    Im = Image.new("RGBA", (n * px, n * px), (255, 255, 255, 255))
    D = ImageDraw.Draw(Im)
    for Y in range(n):
        for X in range(n):
            if R.random() < 0.48:
                D.rectangle([X * px, Y * px, X * px + px - 1, Y * px + px - 1], fill=(25, 25, 30, 255))
    for Ox, Oy in ((0, 0), (n - 7, 0), (0, n - 7)):
        for I, Fill in ((0, (25, 25, 30, 255)), (1, (255, 255, 255, 255)), (2, (25, 25, 30, 255))):
            D.rectangle([(Ox + I) * px, (Oy + I) * px, (Ox + 7 - I) * px - 1, (Oy + 7 - I) * px - 1], fill=Fill)
    return Im


def _chrysanthemum(size: int, color) -> Image.Image:
    """A 16-petal chrysanthemum crest (kiku): separate rounded petals, a second row peeking between them and a
    centre disc with a ring. Drawn as one mask, so overlaps don't darken."""
    S = size * 4  # supersample
    M = Image.new("L", (S, S), 0)
    D = ImageDraw.Draw(M)
    C = S / 2
    Outer, Inner, Disc = S * 0.47, S * 0.20, S * 0.15
    Tip = S * 0.052
    for I in range(16):  # back row, between the front petals
        A = (I + 0.5) * 2 * math.pi / 16
        R = Outer * 0.93
        X, Y = C + math.cos(A) * R, C + math.sin(A) * R
        D.ellipse([X - Tip * 0.8, Y - Tip * 0.8, X + Tip * 0.8, Y + Tip * 0.8], fill=255)
    for I in range(16):  # front petals: wedges with a gap, rounded at the tip
        A = I * 2 * math.pi / 16
        Half = math.pi / 16 * 0.62
        Pts = [(C + math.cos(A - Half * 0.5) * Inner, C + math.sin(A - Half * 0.5) * Inner)]
        for K in range(13):
            T = A - Half + (2 * Half) * K / 12
            Pts.append((C + math.cos(T) * (Outer - Tip), C + math.sin(T) * (Outer - Tip)))
        Pts.append((C + math.cos(A + Half * 0.5) * Inner, C + math.sin(A + Half * 0.5) * Inner))
        D.polygon(Pts, fill=255)
        X, Y = C + math.cos(A) * (Outer - Tip), C + math.sin(A) * (Outer - Tip)
        Rr = math.sin(Half) * (Outer - Tip)
        D.ellipse([X - Rr, Y - Rr, X + Rr, Y + Rr], fill=255)
    D.ellipse([C - Inner, C - Inner, C + Inner, C + Inner], fill=0)  # gap ring around the centre
    D.ellipse([C - Disc, C - Disc, C + Disc, C + Disc], fill=255)
    M = M.resize((size, size), Image.LANCZOS)
    Out = Image.new("RGBA", (size, size), color[:3] + (0,))
    Out.putalpha(M.point(lambda V: V * color[3] // 255))
    return Out


def _emblem(icon: Image.Image | None, size: int) -> Image.Image:
    Out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    if icon is None:
        return Out
    Ic = icon.convert("RGBA").resize((size, size), Image.LANCZOS)
    M = Image.new("L", (size, size), 0)
    ImageDraw.Draw(M).ellipse([0, 0, size - 1, size - 1], fill=255)
    Out.paste(Ic, (0, 0), M)
    return Out


def _card(level, title: str, name: str, user_id: int, icon: Image.Image | None) -> Image.Image:
    Omni = level == "omni"
    Color, Dark = (OMNI, True) if Omni else COLORS[int(level)]
    Im = Image.new("RGBA", (W, H), Color + (255,))
    # soft sheen across the card
    G = Image.linear_gradient("L").rotate(35, expand=True).resize((W, H)).point(lambda V: int(V * 0.16))
    Im = Image.composite(Image.new("RGBA", (W, H), (255, 255, 255, 255)), Im, G)
    D = ImageDraw.Draw(Im)
    Ink = (245, 245, 250) if Dark else (24, 24, 30)
    if Omni:
        Crest = _chrysanthemum(330, (255, 255, 255, 46))
        Shade = _chrysanthemum(330, (0, 0, 0, 40))
        Im.alpha_composite(Shade, (W // 2 - 165 + 3, H // 2 - 165 + 4))
        Im.alpha_composite(Crest, (W // 2 - 165, H // 2 - 165))
        D.rounded_rectangle([46, H - 78, 128, H - 46], 7, fill=(222, 196, 136))
        D.line([(87, H - 78), (87, H - 46)], fill=(170, 140, 80), width=2)
    else:
        Im.alpha_composite(_emblem(icon, 116), (46, 40))
        D.text((180, 34), "EL SÓTANO", font=Font("Oswald.ttf", 64, 600), fill=Ink)
        D.text((184, 112), "SOCIAL", font=Font("Oswald.ttf", 30, 500), fill=Ink)
        Im.alpha_composite(_qr(user_id), (W - 296, 34))
        D.polygon([(W - 98, 62), (W - 98, 148), (W - 46, 105)], fill=Ink)
        D.rounded_rectangle([40, 228, W - 40, 470], 16, fill=(250, 250, 247))
        Size = 84
        while Size > 40 and D.textlength(title, font=Font("Oswald.ttf", Size, 700)) > W - 230:
            Size -= 4
        D.text((80, 246 + (84 - Size) // 2), title, font=Font("Oswald.ttf", Size, 700), fill=(24, 24, 30))
        D.text((84, 354), "TARJETA DE ACCESO", font=Font("Oswald.ttf", 60, 600), fill=(24, 24, 30))
        D.polygon([(W - 118, 305), (W - 118, 393), (W - 66, 349)], fill=(24, 24, 30))
        Bx = W - 186
        D.rounded_rectangle([Bx, 490, Bx + 146, H - 38], 12, outline=Ink, width=6)
        D.text((Bx + 73, 553), str(level), font=Font("Oswald.ttf", 96, 600), fill=Ink, anchor="mm")
        Name = name
        Inter = ImageFont.truetype(str(FONTS / "Inter-Bold.otf"), 38)
        while D.textlength(Name, font=Inter) > W - 300 and len(Name) > 3:
            Name = Name[:-2] + "…"
        D.text((46, 494), Name, font=Inter, fill=Ink)
        D.text((46, 550), f"ID {CardId(user_id)}  ·  NIVEL {level}", font=Font("CourierPrime-Bold.ttf", 25), fill=Ink)
    # printed-plastic grain
    Noise = Image.effect_noise((W, H), 22).point(lambda V: int(V * 0.10))
    Im = Image.composite(Image.new("RGBA", (W, H), (255, 255, 255, 255)), Im, Noise)
    Mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(Mask).rounded_rectangle([0, 0, W - 1, H - 1], RADIUS, fill=255)
    Im.putalpha(Mask)
    return Im


def Draw(level, title: str, name: str, user_id: int, icon_bytes: bytes | None = None) -> bytes:
    """The card on a dark mat, as PNG bytes. level: 1-5 or "omni"."""
    Icon = None
    if icon_bytes:
        try:
            Icon = Image.open(io.BytesIO(icon_bytes))
        except Exception:
            Icon = None
    Card = _card(level, title, name, user_id, Icon)
    Bg = Image.new("RGB", (W + 2 * PAD, H + 2 * PAD), (28, 27, 30))
    Grain = Image.effect_noise(Bg.size, 40).filter(ImageFilter.GaussianBlur(0.8))
    Bg = Image.composite(Image.new("RGB", Bg.size, (44, 42, 46)), Bg, Grain.point(lambda V: int(V * 0.35)))
    Shadow = Image.new("RGBA", Bg.size, (0, 0, 0, 0))
    ImageDraw.Draw(Shadow).rounded_rectangle([PAD + 6, PAD + 14, PAD + W + 6, PAD + H + 14], RADIUS, fill=(0, 0, 0, 170))
    Bg = Bg.convert("RGBA")
    Bg.alpha_composite(Shadow.filter(ImageFilter.GaussianBlur(14)))
    Bg.alpha_composite(Card, (PAD, PAD))
    # a soft light reflection, like a photo taken under a lamp
    Glare = Image.new("L", Bg.size, 0)
    ImageDraw.Draw(Glare).ellipse([-Bg.width * 0.2, -Bg.height * 0.9, Bg.width * 0.7, Bg.height * 0.55], fill=26)
    Bg = Image.composite(Image.new("RGBA", Bg.size, (255, 255, 255, 255)), Bg, Glare.filter(ImageFilter.GaussianBlur(80)))
    Out = io.BytesIO()
    Bg.convert("RGB").save(Out, "PNG", optimize=True)
    return Out.getvalue()


def EmojiImage(level) -> bytes:
    """A small blank card for an emoji (128×128, transparent): the level's colour, an empty white panel and a
    dark strip; the Omni one is plain purple with the chrysanthemum."""
    S = 512  # drawn big, then shrunk
    Im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    Cw, Ch = int(S * 0.96), int(S * 0.96 / 1.586)
    X0, Y0 = (S - Cw) // 2, (S - Ch) // 2
    Omni = level == "omni"
    Color = OMNI if Omni else COLORS[int(level)][0]
    Card = Image.new("RGBA", (Cw, Ch), Color + (255,))
    G = Image.linear_gradient("L").rotate(35, expand=True).resize((Cw, Ch)).point(lambda V: int(V * 0.16))
    Card = Image.composite(Image.new("RGBA", (Cw, Ch), (255, 255, 255, 255)), Card, G)
    D = ImageDraw.Draw(Card)
    if Omni:
        Crest = _chrysanthemum(int(Ch * 0.62), (255, 255, 255, 70))
        Card.alpha_composite(Crest, ((Cw - Crest.width) // 2, (Ch - Crest.height) // 2))
    else:
        D.rounded_rectangle([int(Cw * 0.06), int(Ch * 0.36), int(Cw * 0.94), int(Ch * 0.72)], int(Ch * 0.05), fill=(250, 250, 247))
        D.rounded_rectangle([int(Cw * 0.70), int(Ch * 0.08), int(Cw * 0.86), int(Ch * 0.28)], int(Ch * 0.02), fill=(30, 30, 36))
        D.ellipse([int(Cw * 0.06), int(Ch * 0.08), int(Cw * 0.06) + int(Ch * 0.20), int(Ch * 0.28)], fill=(255, 255, 255, 190))
    D.rounded_rectangle([int(Cw * 0.08), int(Ch * 0.78), int(Cw * 0.20), int(Ch * 0.92)], int(Ch * 0.02), fill=(222, 196, 136))
    M = Image.new("L", (Cw, Ch), 0)
    ImageDraw.Draw(M).rounded_rectangle([0, 0, Cw - 1, Ch - 1], int(Ch * 0.10), fill=255)
    Card.putalpha(M)
    Shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(Shadow).rounded_rectangle([X0 + 6, Y0 + 12, X0 + Cw + 6, Y0 + Ch + 12], int(Ch * 0.10), fill=(0, 0, 0, 110))
    Im.alpha_composite(Shadow.filter(ImageFilter.GaussianBlur(10)))
    Im.alpha_composite(Card, (X0, Y0))
    Out = io.BytesIO()
    Im.resize((128, 128), Image.LANCZOS).save(Out, "PNG")
    return Out.getvalue()
