"""
The rank card (like Tatsu's): the member's banner as background, avatar, name, position, progress to the next role
and points. Banners: the server's (assets/banners, 1500x600) or the one they uploaded (tag holders, approved).

Names are drawn as people write them: fancy unicode letters (𝐕𝐢𝐧𝐜𝐞) are turned into normal ones, emojis are drawn
in color, and anything Inter can't draw falls back to DejaVu.
"""

import io
import os
import unicodedata
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "assets", "fonts")
BANNERS = os.path.join(ROOT, "assets", "banners")
W, H = 1500, 600
RADIUS = 44

# The server's banners: id -> (name shown, file)
BANNER_LIST = [
    ("01_seda_abstracta", "Seda abstracta"), ("02_papel_enso", "Papel y ensō"), ("03_ciudad_noche", "Ciudad de noche"),
    ("04_sakura_mankai", "Sakura · Mankai"), ("05_loto_hana", "Loto · Hana"), ("06_espacio", "Espacio"),
    ("07_geometrico_seigaiha", "Seigaiha"), ("08_acuarela_sumie", "Acuarela sumi-e"), ("09_chica_qipao", "Qipao"),
    ("10_chica_sobre_rojo", "Sobre rojo"), ("11_navidad_torii", "Navidad · Torii"), ("12_navidad_esferas", "Navidad · Esferas"),
]
DEFAULT_BANNER = "01_seda_abstracta"
NAMES = dict(BANNER_LIST)


def BannerPath(banner_id: str) -> str | None:
    if banner_id not in NAMES:
        return None
    return os.path.join(BANNERS, f"{banner_id}.jpg")


@lru_cache(maxsize=16)
def BannerImage(banner_id: str) -> Image.Image:
    Path = BannerPath(banner_id) or BannerPath(DEFAULT_BANNER)
    return Image.open(Path).convert("RGB")


def Cover(image: Image.Image, size=(W, H)) -> Image.Image:
    """Crops and scales to fill `size` (keeps the centre)."""
    return ImageOps.fit(image.convert("RGB"), size, Image.LANCZOS, centering=(0.5, 0.5))


def PrepareUpload(data: bytes, size=(W, H)) -> bytes:
    """A banner someone uploaded -> a JPEG of `size` (1500x600; cropped to fit). Raises ValueError if it isn't an image."""
    try:
        Picture = Image.open(io.BytesIO(data))
        Picture.load()
    except Exception:
        raise ValueError("Eso no es una imagen que pueda abrir (usa PNG, JPG o WEBP).")
    if Picture.width < 600 or Picture.height < 240:
        raise ValueError("La imagen es muy pequeña: mínimo 600×240 (lo ideal, 1500×600).")
    Out = io.BytesIO()
    Cover(ImageOps.exif_transpose(Picture), size).save(Out, "JPEG", quality=88, optimize=True, progressive=True)
    return Out.getvalue()


# ---------------- text ----------------


@lru_cache(maxsize=64)
def Font(size: int, weight: str = "bold") -> ImageFont.FreeTypeFont:
    File = {"bold": "Inter-Bold.otf", "semi": "Inter-SemiBold.otf"}[weight]
    try:
        return ImageFont.truetype(os.path.join(FONTS, File), size)
    except OSError:
        return ImageFont.truetype(os.path.join(FONTS, "DejaVuSans-Bold.ttf"), size)


@lru_cache(maxsize=16)
def Fallback(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(os.path.join(FONTS, "DejaVuSans-Bold.ttf"), size)


def Pixels(font: ImageFont.FreeTypeFont, char: str) -> bytes:
    Size = font.size * 2
    Canvas = Image.new("L", (Size, Size), 0)
    ImageDraw.Draw(Canvas).text((font.size // 2, 0), char, font=font, fill=255)
    return Canvas.tobytes()


@lru_cache(maxsize=4096)
def HasGlyph(font: ImageFont.FreeTypeFont, char: str) -> bool:
    """False when the font would draw its "missing" box for this character."""
    if char.isspace():
        return True
    return Pixels(font, char) != Pixels(font, "\U0010FFFD")


def IsEmoji(char: str) -> bool:
    C = ord(char)
    return 0x1F000 <= C <= 0x1FAFF or 0x2600 <= C <= 0x27BF or 0x2B00 <= C <= 0x2BFF or C in (0x203C, 0x2049, 0x2122, 0x2139, 0x3030, 0x303D)


JOINERS = {0x200D, 0xFE0F, 0xFE0E, 0x20E3} | set(range(0x1F3FB, 0x1F400)) | set(range(0xE0020, 0xE0080))


def Clean(text: str) -> str:
    """Fancy letters -> normal ones (𝐕𝐢𝐧𝐜𝐞 -> Vince), without touching emojis."""
    return "".join(C if IsEmoji(C) or ord(C) in JOINERS else unicodedata.normalize("NFKC", C) for C in text or "")


def Runs(text: str, font) -> list[tuple[str, str]]:
    """[(kind, text)] with kind "text", "fallback" or "emoji" (emoji sequences kept together)."""
    Out: list[list] = []
    Chars = list(text)
    I = 0
    while I < len(Chars):
        C = Chars[I]
        Next = Chars[I + 1] if I + 1 < len(Chars) else ""
        if IsEmoji(C) and (ord(C) >= 0x10000 or Next == "\ufe0f" or HasColorEmoji(C)):
            Seq = C
            I += 1
            while I < len(Chars) and (ord(Chars[I]) in JOINERS or (Seq.endswith("‍") and IsEmoji(Chars[I]))):
                Seq += Chars[I]
                I += 1
            Out.append(["emoji", Seq])
            continue
        if ord(C) in JOINERS:
            I += 1
            continue
        Kind = "text" if HasGlyph(font, C) else "fallback"
        if Kind == "fallback" and not HasGlyph(Fallback(font.size), C):
            I += 1  # no font can draw it: better nothing than a box
            continue
        if Out and Out[-1][0] == Kind:
            Out[-1][1] += C
        else:
            Out.append([Kind, C])
        I += 1
    return [(K, T) for K, T in Out]


@lru_cache(maxsize=1024)
def HasColorEmoji(char: str) -> bool:
    """Symbols like ♡ or ★ are text in most fonts: only draw them as emoji if the color font has them."""
    from core.economy.cards import UnicodeEmoji

    return UnicodeEmoji(char) is not None


def EmojiImage(seq: str, size: int) -> Image.Image | None:
    from core.economy.cards import UnicodeEmoji

    Picture = UnicodeEmoji(seq)
    if Picture is None:
        return None
    Ratio = size / max(Picture.width, Picture.height)
    return Picture.resize((max(1, round(Picture.width * Ratio)), max(1, round(Picture.height * Ratio))), Image.LANCZOS)


def RunWidth(kind: str, text: str, font) -> float:
    if kind == "emoji":
        return font.size * 1.1
    return (font if kind == "text" else Fallback(font.size)).getlength(text)


def TextWidth(text: str, font) -> float:
    return sum(RunWidth(K, T, font) for K, T in Runs(text, font))


def Fit(text: str, font, width: float) -> str:
    if TextWidth(text, font) <= width:
        return text
    while text and TextWidth(text + "…", font) > width:
        text = text[:-1]
    return text.rstrip() + "…"


def DrawText(canvas: Image.Image, xy, text: str, font, fill, shadow: bool = True, anchor_right: bool = False):
    """Draws text with emojis and fallback glyphs; y is the top of the line."""
    X, Y = xy
    if anchor_right:
        X -= TextWidth(text, font)
    Layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    D = ImageDraw.Draw(Layer)
    Ascent = font.getmetrics()[0]
    Cursor = X
    Emojis = []
    for Kind, Part in Runs(text, font):
        if Kind == "emoji":
            Emojis.append((Cursor, Part))
            Cursor += RunWidth(Kind, Part, font)
            continue
        F = font if Kind == "text" else Fallback(font.size)
        Offset = Ascent - F.getmetrics()[0]
        D.text((Cursor, Y + Offset), Part, font=F, fill=fill)
        Cursor += F.getlength(Part)
    if shadow:
        Shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        Shadow.putalpha(Layer.getchannel("A").point(lambda A: int(A * 0.55)))
        canvas.alpha_composite(Shadow.filter(ImageFilter.GaussianBlur(6)), (0, 3))
    canvas.alpha_composite(Layer)
    for Cx, Seq in Emojis:
        Picture = EmojiImage(Seq, int(font.size * 0.95))
        if Picture:
            canvas.alpha_composite(Picture.convert("RGBA"), (int(Cx), int(Y + Ascent - Picture.height * 0.9)))


# ---------------- the card ----------------


def Overlay(card: Image.Image, paint):
    """Draws semi-transparent shapes blended over the card (ImageDraw alone would replace the pixels)."""
    Layer = Image.new("RGBA", card.size, (0, 0, 0, 0))
    paint(ImageDraw.Draw(Layer))
    card.alpha_composite(Layer)


def Rounded(size, radius) -> Image.Image:
    Mask = Image.new("L", size, 0)
    ImageDraw.Draw(Mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255)
    return Mask


def Coins(n: int) -> str:
    return f"{int(n):,}".replace(",", ".")


def Draw(background: Image.Image, avatar: bytes | None, name: str, rank: int | None, points: int, prev_points: int,
         next_name: str | None, next_points: int | None, role_name: str | None, role_color: tuple | None,
         era: tuple[int, int] | None, server: str) -> bytes:
    """The card as WEBP bytes. role_color: the current reward role's color (the accent), or None."""
    Accent = role_color or (187, 168, 150)
    Card = Cover(background).convert("RGBA")
    # Darker on the left (where the text is), lighter on the right (the art).
    Shade = Image.new("L", (W, 1))
    for X in range(W):
        Shade.putpixel((X, 0), int(205 - 120 * (X / W)))
    Card.alpha_composite(Image.merge("RGBA", (Image.new("L", (W, H), 8),) * 3 + (Shade.resize((W, H)),)))
    # Glass column with the avatar.
    Column = (40, 40, 400, H - 40)
    Glass = Card.crop(Column).filter(ImageFilter.GaussianBlur(18))
    Glass.alpha_composite(Image.new("RGBA", Glass.size, (255, 255, 255, 26)))
    Card.paste(Glass, Column[:2], Rounded(Glass.size, 34))
    Overlay(Card, lambda D: D.rounded_rectangle(Column, radius=34, outline=(255, 255, 255, 60), width=2))
    Side = 280
    if avatar:
        try:
            Face = ImageOps.fit(Image.open(io.BytesIO(avatar)).convert("RGBA"), (Side, Side), Image.LANCZOS)
            Card.paste(Face, (80, 72), Rounded((Side, Side), 40))
        except Exception:
            avatar = None
    if not avatar:
        ImageDraw.Draw(Card).rounded_rectangle((80, 72, 80 + Side, 72 + Side), radius=40, fill=Accent + (255,))
    # The pill under the avatar: the current role (or the Tatsu era).
    Pill = (80, 392, 80 + Side, 462)
    Overlay(Card, lambda D: D.rounded_rectangle(Pill, radius=35, fill=Accent + (190,), outline=(255, 255, 255, 70), width=2))
    PillText = Fit(Clean(role_name) if role_name else "Sin rango aún", Font(30, "semi"), Side - 40)
    PillFont = Font(30, "semi")
    DrawText(Card, (80 + Side / 2 - TextWidth(PillText, PillFont) / 2, 409), PillText, PillFont, (255, 255, 255, 255))
    if era:
        Era = f"Era Tatsu #{era[0]}"
        DrawText(Card, (80 + Side / 2 - TextWidth(Era, Font(24, "semi")) / 2, 490), Era, Font(24, "semi"), (255, 255, 255, 190), shadow=False)
    # Name and position.
    Left, Right = 450, W - 60
    RankText = f"#{rank}" if rank else ""
    RankFont = Font(76)
    RankWidth = TextWidth(RankText, RankFont) if RankText else 0
    NameFont = Font(66)
    DrawText(Card, (Left, 78), Fit(Clean(name), NameFont, Right - Left - RankWidth - 40), NameFont, (255, 255, 255, 255))
    if RankText:
        DrawText(Card, (Right, 70), RankText, RankFont, (255, 255, 255, 255), anchor_right=True)
    # Progress to the next role.
    Bar = (Left, 250, Right, 318)
    Overlay(Card, lambda D: D.rounded_rectangle(Bar, radius=34, fill=(255, 255, 255, 40), outline=(255, 255, 255, 70), width=2))
    if next_points:
        Done = max(0.0, min(1.0, (points - prev_points) / max(1, next_points - prev_points)))
        Label = f"{Coins(points)} / {Coins(next_points)} · siguiente: {Clean(next_name or '')}"
    else:
        Done, Label = 1.0, "Todos los roles conseguidos"
    if Done > 0:
        Fill = int(Bar[0] + (Bar[2] - Bar[0]) * Done)
        Layer = Image.new("RGBA", Card.size, (0, 0, 0, 0))
        ImageDraw.Draw(Layer).rounded_rectangle((Bar[0], Bar[1], max(Fill, Bar[0] + 68), Bar[3]), radius=34, fill=Accent + (215,))
        Card.alpha_composite(Layer)
    LabelFont = Font(30, "semi")
    Label = Fit(Label, LabelFont, Right - Left - 60)
    DrawText(Card, ((Left + Right) / 2 - TextWidth(Label, LabelFont) / 2, 266), Label, LabelFont, (255, 255, 255, 255))
    # Points.
    DrawText(Card, (Left + 6, 352), "Puntos", Font(34, "semi"), (255, 255, 255, 210))
    DrawText(Card, (Right, 346), Coins(points), Font(44), (255, 255, 255, 255), anchor_right=True)
    Overlay(Card, lambda D: D.line((Left + 6, 420, Right, 420), fill=(255, 255, 255, 45), width=2))
    DrawText(Card, (Left + 6, 500), Fit(Clean(server), Font(26, "semi"), 700) + " · la nueva era", Font(26, "semi"), (255, 255, 255, 150), shadow=False)
    # Rounded corners.
    Out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    Out.paste(Card, (0, 0), Rounded((W, H), RADIUS))
    Buffer = io.BytesIO()
    Out.save(Buffer, "WEBP", quality=88, method=4)
    return Buffer.getvalue()


def Gallery() -> bytes:
    """All the server's banners in one image, numbered (to choose one)."""
    Thumb = (450, 180)
    Cols, Gap = 3, 18
    Rows = (len(BANNER_LIST) + Cols - 1) // Cols
    Sheet = Image.new("RGBA", (Cols * Thumb[0] + (Cols + 1) * Gap, Rows * Thumb[1] + (Rows + 1) * Gap), (17, 17, 20, 255))
    for I, (Id, Name) in enumerate(BANNER_LIST):
        X, Y = Gap + (I % Cols) * (Thumb[0] + Gap), Gap + (I // Cols) * (Thumb[1] + Gap)
        Tile = Cover(BannerImage(Id), Thumb).convert("RGBA")
        Sheet.paste(Tile, (X, Y), Rounded(Thumb, 18))
        Overlay(Sheet, lambda D: D.rounded_rectangle((X + 10, Y + 10, X + 64, Y + 52), radius=12, fill=(0, 0, 0, 170)))
        ImageDraw.Draw(Sheet).text((X + 37, Y + 31), f"{I + 1:02d}", font=Font(24), fill=(255, 255, 255, 255), anchor="mm")
        DrawText(Sheet, (X + 14, Y + Thumb[1] - 46), Name, Font(24, "semi"), (255, 255, 255, 235))
    Buffer = io.BytesIO()
    Sheet.convert("RGB").save(Buffer, "JPEG", quality=86)
    return Buffer.getvalue()


# ---------------- the profile card (/perfil) ----------------

PW, PH = 1500, 920
BODY = (19, 16, 18)


def Wrap(text: str, font, width: float, lines: int = 2) -> list[str]:
    Words, Out, Line = text.split(), [], ""
    for Word in Words:
        Test = f"{Line} {Word}".strip()
        if TextWidth(Test, font) <= width:
            Line = Test
        else:
            if Line:
                Out.append(Line)
            Line = Word
    if Line:
        Out.append(Line)
    if len(Out) > lines:
        Out = Out[:lines]
        Out[-1] = Fit(Out[-1] + " …", font, width)
    return [Fit(L, font, width) for L in Out]


def DrawProfile(background: Image.Image, avatar: bytes | None, name: str, bio: str | None, role_name: str | None,
                role_color: tuple | None, rank: int | None, points: int, next_name: str | None, next_points: int | None,
                karma: int | None, coins: int | None, badges: list[tuple[str, tuple]], server: str,
                medals: list | None = None, figure: Image.Image | None = None) -> bytes:
    """The profile card as WEBP bytes: banner on top, avatar over its edge, name, role, badges, bio and stats.
    figure: their city avatar with its pet (core/city/figure.py), standing on the right of the banner."""
    Accent = role_color or (187, 168, 150)
    Card = Image.new("RGBA", (PW, PH), BODY + (255,))
    Top = 540
    Banner = Cover(background, (PW, Top)).convert("RGBA")
    Fade = Image.new("L", (1, Top))
    for Y in range(Top):
        Fade.putpixel((0, Y), int(max(0, (Y - Top + 220) / 220) * 255))
    Banner.alpha_composite(Image.merge("RGBA", [Image.new("L", (PW, Top), C) for C in BODY] + [Fade.resize((PW, Top))]))
    Card.paste(Banner, (0, 0))
    # A soft glow of the role color behind the body.
    Glow = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    ImageDraw.Draw(Glow).ellipse((-200, Top - 60, 900, PH + 300), fill=Accent + (40,))
    Card.alpha_composite(Glow.filter(ImageFilter.GaussianBlur(120)))
    # Avatar over the banner's edge.
    Side, Ax, Ay = 260, 70, 400
    Overlay(Card, lambda D: D.rounded_rectangle((Ax - 10, Ay - 10, Ax + Side + 10, Ay + Side + 10), radius=58, fill=BODY + (255,)))
    Overlay(Card, lambda D: D.rounded_rectangle((Ax - 4, Ay - 4, Ax + Side + 4, Ay + Side + 4), radius=52, outline=Accent + (255,), width=4))
    Face = None
    if avatar:
        try:
            Face = ImageOps.fit(Image.open(io.BytesIO(avatar)).convert("RGBA"), (Side, Side), Image.LANCZOS)
        except Exception:
            Face = None
    if Face is None:
        Face = Image.new("RGBA", (Side, Side), Accent + (255,))
    Card.paste(Face, (Ax, Ay), Rounded((Side, Side), 48))
    # Their city avatar and pet, standing over the stats (the name and the badges stop before it).
    Right = PW - 60
    if figure is not None:
        Fig = figure.convert("RGBA")
        if Fig.height > 420:
            Fig = Fig.resize((Fig.width * 420 // Fig.height, 420), Image.NEAREST)
        Fx, Fy = PW - 70 - Fig.width, 700 - Fig.height
        Shadow = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
        ImageDraw.Draw(Shadow).ellipse((Fx - 10, 684, Fx + Fig.width + 10, 712), fill=(0, 0, 0, 120))
        Card.alpha_composite(Shadow.filter(ImageFilter.GaussianBlur(6)))
        Card.alpha_composite(Fig, (Fx, Fy))
        Right = Fx - 24
    # Name, role and position.
    X = Ax + Side + 50
    NameFont = Font(64)
    DrawText(Card, (X, 548), Fit(Clean(name), NameFont, Right - X), NameFont, (255, 255, 255, 255))
    Line = 636
    PillFont = Font(26, "semi")
    Role = Fit(Clean(role_name) if role_name else "Sin rango aún", PillFont, 320)
    PillW = TextWidth(Role, PillFont) + 44
    Overlay(Card, lambda D: D.rounded_rectangle((X, Line, X + PillW, Line + 46), radius=23, fill=Accent + (200,)))
    DrawText(Card, (X + 22, Line + 8), Role, PillFont, (255, 255, 255, 255), shadow=False)
    Cursor = X + PillW + 14
    SmallFont = Font(22, "semi")
    for Text, Color in badges:
        Text = Clean(Text)
        Width = TextWidth(Text, SmallFont) + 32
        if Cursor + Width > Right:
            break
        Overlay(Card, lambda D, Cx=Cursor, Wd=Width, Co=Color: D.rounded_rectangle((Cx, Line + 4, Cx + Wd, Line + 42), radius=19,
                                                                                  fill=Co + (70,), outline=Co + (200,), width=2))
        DrawText(Card, (Cursor + 16, Line + 11), Text, SmallFont, (255, 255, 255, 240), shadow=False)
        Cursor += Width + 10
    # Bio (left) and stats (right).
    BioFont = Font(28, "semi")
    Bio = Clean(bio or "").strip() or "Sin frase todavía. Ponla con /tarjeta bio."
    for I, Text in enumerate(Wrap(Bio, BioFont, 720, 2)):
        DrawText(Card, (Ax, 742 + I * 40), Text, BioFont, (255, 255, 255, 215 if bio else 130), shadow=False)
    Stats = [
        ("Puntos", Coins(points), f"siguiente: {Clean(next_name)}" if next_name else "todos los roles"),
        ("Puesto", f"#{rank}" if rank else "—", "en el ranking"),
        ("Karma", Coins(karma) if karma is not None else "—", "/karma dar"),
        ("Monedas", Coins(coins) if coins is not None else "—", "economía"),
    ]
    BoxW, BoxH, Gap = 300, 86, 12
    Bx = PW - 60 - 2 * BoxW - Gap
    for I, (Label, Value, Sub) in enumerate(Stats):
        Cx, Cy = Bx + (I % 2) * (BoxW + Gap), 714 + (I // 2) * (BoxH + Gap)
        Overlay(Card, lambda D, Cx=Cx, Cy=Cy: D.rounded_rectangle((Cx, Cy, Cx + BoxW, Cy + BoxH), radius=22, fill=(255, 255, 255, 14), outline=(255, 255, 255, 40), width=2))
        DrawText(Card, (Cx + 20, Cy + 10), Label, Font(22, "semi"), (255, 255, 255, 150), shadow=False)
        DrawText(Card, (Cx + 20, Cy + 38), Fit(Value, Font(34), BoxW - 40), Font(34), (255, 255, 255, 255), shadow=False)
        DrawText(Card, (Cx + BoxW - 20, Cy + 14), Fit(Sub, Font(18, "semi"), 150), Font(18, "semi"), Accent + (230,), shadow=False, anchor_right=True)
    # The featured medals (core/medals.py): 48 px icons under the bio, the server's name after them.
    Foot = Ax
    for Icon in (medals or [])[:5]:
        Icon = Icon.convert("RGBA")
        if Icon.size != (48, 48):
            Icon = Icon.resize((48, 48), Image.NEAREST if Icon.width <= 48 else Image.LANCZOS)
        Card.alpha_composite(Icon, (Foot, 832))
        Foot += 60
    DrawText(Card, (Foot + (10 if medals else 0), PH - 52 if not medals else 844), Fit(Clean(server), Font(22, "semi"), 600 - (Foot - Ax)),
             Font(22, "semi"), (255, 255, 255, 90), shadow=False)
    Out = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    Out.paste(Card, (0, 0), Rounded((PW, PH), RADIUS))
    Buffer = io.BytesIO()
    Out.save(Buffer, "WEBP", quality=88, method=4)
    return Buffer.getvalue()


# ---------------- the weekly podium ----------------

MEDALS = [(241, 196, 15), (200, 206, 212), (205, 127, 50)]


def Circle(size: int) -> Image.Image:
    Mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(Mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    return Mask.resize((size, size), Image.LANCZOS)


def DrawPodium(background: Image.Image, entries: list[tuple[bytes | None, str, int]], title: str, subtitle: str) -> bytes:
    """The top 3 of the week on their pedestals (2nd, 1st, 3rd), over one of the server's banners. WEBP bytes."""
    Width, Height = 1500, 780
    Card = Cover(background, (Width, Height)).convert("RGBA")
    Card.alpha_composite(Image.new("RGBA", (Width, Height), (8, 6, 8, 150)))
    Glow = Image.new("RGBA", (Width, Height), (0, 0, 0, 0))
    ImageDraw.Draw(Glow).ellipse((450, 160, 1050, 700), fill=MEDALS[0] + (45,))
    Card.alpha_composite(Glow.filter(ImageFilter.GaussianBlur(110)))
    TitleFont = Font(64)
    DrawText(Card, (Width / 2 - TextWidth(title, TitleFont) / 2, 36), title, TitleFont, (255, 255, 255, 255))
    SubFont = Font(28, "semi")
    DrawText(Card, (Width / 2 - TextWidth(subtitle, SubFont) / 2, 116), subtitle, SubFont, (255, 255, 255, 190), shadow=False)
    # (position, centre x, pedestal height, avatar size)
    Layout = [(2, 380, 170, 170), (1, 750, 240, 210), (3, 1120, 130, 170)]
    for Place, Cx, Tall, Side in Layout:
        Color = MEDALS[Place - 1]
        Top = Height - 30 - Tall
        Overlay(Card, lambda D, Cx=Cx, Top=Top: D.rounded_rectangle((Cx - 160, Top, Cx + 160, Height - 30), radius=26,
                                                                    fill=(255, 255, 255, 26), outline=(255, 255, 255, 60), width=2))
        Number = str(Place)
        NumFont = Font(96)
        DrawText(Card, (Cx - TextWidth(Number, NumFont) / 2, Top + Tall / 2 - 62), Number, NumFont, Color + (150,), shadow=False)
        Entry = entries[Place - 1] if Place - 1 < len(entries) else None
        PointsY, NameY = Top - 46, Top - 96
        AvatarY = NameY - 22 - Side
        Overlay(Card, lambda D, Cx=Cx, AvatarY=AvatarY, Side=Side, Color=Color: D.ellipse(
            (Cx - Side / 2 - 8, AvatarY - 8, Cx + Side / 2 + 8, AvatarY + Side + 8), fill=Color + (255,)))
        Face = None
        if Entry and Entry[0]:
            try:
                Face = ImageOps.fit(Image.open(io.BytesIO(Entry[0])).convert("RGBA"), (Side, Side), Image.LANCZOS)
            except Exception:
                Face = None
        if Face is None:
            Face = Image.new("RGBA", (Side, Side), (40, 34, 38, 255))
        Card.paste(Face, (int(Cx - Side / 2), int(AvatarY)), Circle(Side))
        Name = Fit(Clean(Entry[1]), Font(36), 330) if Entry else "—"
        DrawText(Card, (Cx - TextWidth(Name, Font(36)) / 2, NameY), Name, Font(36), (255, 255, 255, 255))
        if Entry:
            Points = f"{Coins(Entry[2])} puntos"
            DrawText(Card, (Cx - TextWidth(Points, Font(26, "semi")) / 2, PointsY), Points, Font(26, "semi"), Color + (255,), shadow=False)
    Out = Image.new("RGBA", (Width, Height), (0, 0, 0, 0))
    Out.paste(Card, (0, 0), Rounded((Width, Height), RADIUS))
    Buffer = io.BytesIO()
    Out.save(Buffer, "WEBP", quality=88, method=4)
    return Buffer.getvalue()
