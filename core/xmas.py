"""
El Arbolito: Christmas on the website. Everyone decorates a pixel-art tree, and leaves gifts under other people's
trees: a box they choose, a short message, a song and up to 500 coins (no tax). Gifts stay closed until Christmas Day.

The season is read in the server's own time (the economy's utc_offset):
  - from 1 December: the tab shows up; trees and gifts can be made;
  - until the end of 25 December: gifts can be left (one per person and tree);
  - from 25 December: each one opens the gifts under their tree;
  - until 6 January (included): the tab stays, so nobody misses their gifts. Then it hides until next year.
"""

import re
from datetime import date, datetime, timedelta, timezone

TREES = "xmas_trees"
GIFTS = "xmas_gifts"

MAX_COINS = 500
MESSAGE_MAX = 280
MAX_SENT = 60  # gifts one person can leave in a season

# id -> (name, hex). Shared with the website's drawing (it gets them from GET /api/arbolito). The tree art is a kit an
# artist friend of LOJI made for us: one fir in ten skirt colours, twinkling lights, ornament sets and four stars.
TREE_COLORS = {
    "rojo": ("Rojo", "#7a1d1d"), "verde": ("Verde", "#4f7f43"), "marino": ("Marino", "#1f2d6b"), "turquesa": ("Turquesa", "#17707d"),
    "ambar": ("Ámbar", "#8a5a12"), "morado": ("Morado", "#4f2e6a"), "amarillo": ("Amarillo", "#b3ad55"), "ciruela": ("Ciruela", "#5e3558"),
    "blanco": ("Blanco", "#d6d6d6"), "gris": ("Gris", "#5c5c5c"),
}
TOPPERS = {"dorada": "Dorada", "plata": "Plateada", "roja": "Roja", "rosa": "Rosa"}
LIGHTS = {"calidas": "Cálidas", "colores": "De colores", "sin": "Sin luces"}
BALLS = {"lisas": "Lisas", "rayas": "Rayas", "nordicas": "Nórdicas", "zigzag": "Zigzag", "cruces": "Cruces", "gotas": "Gotas",
         "estrellas": "Estrellas", "mezcla": "Mezcla", "sin": "Sin bolas"}

SHAPES = {"cubo": "Cubo", "alta": "Alta", "plana": "Plana", "sombrerera": "Sombrerera"}
WRAPS = {"lisa": ("Lisa", "de siempre"), "brillante": ("Brillante", "con brillo"), "rayas": ("Rayas", "como las bolas"),
         "nordico": ("Nórdico", "de jersey"), "cruces": ("Cruces", "bordadas"), "lunares": ("Lunares", "clásico"),
         "escoces": ("Escocés", "tartán"), "copos": ("Copos", "nieve")}
# the kit's ornament colours, so the boxes match the tree
GIFT_COLORS = {
    "rojo": ("Rojo", "#8a1b1b"), "marino": ("Marino", "#26355a"), "bosque": ("Bosque", "#2c4a25"), "petroleo": ("Petróleo", "#17656b"),
    "mostaza": ("Mostaza", "#9a8829"), "plata": ("Plata", "#a6a6a6"), "azul": ("Azul", "#3b558a"), "naranja": ("Naranja", "#a25a26"),
    "malva": ("Malva", "#714161"), "negro": ("Negro", "#262626"), "gris": ("Gris", "#555555"), "rosa": ("Rosa", "#d29898"),
}

DEFAULT_TREE = {"color": "rojo", "topper": "dorada", "lights": "calidas", "balls": "lisas"}


class XmasError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def Options() -> dict:
    """Everything the website needs to draw and to offer, from one place."""
    return {
        "colors": [{"id": K, "name": N, "hex": H} for K, (N, H) in TREE_COLORS.items()],
        "toppers": [{"id": K, "name": N} for K, N in TOPPERS.items()],
        "lights": [{"id": K, "name": N} for K, N in LIGHTS.items()],
        "balls": [{"id": K, "name": N} for K, N in BALLS.items()],
        "shapes": [{"id": K, "name": N} for K, N in SHAPES.items()],
        "wraps": [{"id": K, "name": N, "note": S} for K, (N, S) in WRAPS.items()],
        "gift_colors": [{"id": K, "name": N, "hex": H} for K, (N, H) in GIFT_COLORS.items()],
        "max_coins": MAX_COINS, "message_max": MESSAGE_MAX,
    }


# ---------------- the season ----------------

def Local(now: datetime, offset: int) -> datetime:
    """`now` (UTC) in the server's time, without a zone."""
    return (now.astimezone(timezone.utc) + timedelta(hours=offset)).replace(tzinfo=None)


def Year(now: datetime, offset: int) -> int:
    """The season a moment belongs to: December's year (January belongs to the December before)."""
    L = Local(now, offset)
    return L.year if L.month >= 7 else L.year - 1


def Utc(day: datetime, offset: int) -> datetime:
    """A local time -> UTC."""
    return (day - timedelta(hours=offset)).replace(tzinfo=timezone.utc)


def Season(now: datetime, offset: int) -> dict:
    """Where we are: phase is "soon" (before December), "gifting" (until the 24th), "christmas" (the 25th: gifts can be
    opened and still left), "opening" (26 Dec - 6 Jan: only opening) or "closed"."""
    Y = Year(now, offset)
    Starts, Opens = datetime(Y, 12, 1), datetime(Y, 12, 25)
    LastGift, Ends = datetime(Y, 12, 26), datetime(Y + 1, 1, 7)
    L = Local(now, offset)
    if L < Starts:
        Phase = "soon"
    elif L < Opens:
        Phase = "gifting"
    elif L < LastGift:
        Phase = "christmas"
    elif L < Ends:
        Phase = "opening"
    else:
        Phase = "closed"
    return {"year": Y, "phase": Phase, "open": Phase in ("gifting", "christmas", "opening"),
            "can_give": Phase in ("gifting", "christmas"), "can_open": Phase in ("christmas", "opening"),
            "opens_at": Utc(Opens, offset).isoformat(), "gifts_until": Utc(LastGift, offset).isoformat(),
            "ends_at": Utc(Ends, offset).isoformat()}


def Christmas(now: datetime, offset: int) -> date:
    return date(Year(now, offset), 12, 25)


# ---------------- checking what people send ----------------

def Pick(value, choices: dict, what: str) -> str:
    if value not in choices:
        raise XmasError(f"Elige {what}.")
    return value


def CheckTree(body: dict) -> dict:
    return {"color": Pick(body.get("color"), TREE_COLORS, "el color del árbol"),
            "topper": Pick(body.get("topper"), TOPPERS, "el remate"),
            "lights": Pick(body.get("lights"), LIGHTS, "las luces"),
            "balls": Pick(body.get("balls"), BALLS, "las bolas")}


LINK = re.compile(r"(https?://|discord\.gg/|discord(?:app)?\.com/invite)", re.I)


def CleanMessage(text) -> str:
    """A short message: no links or mass mentions, at most 6 lines."""
    Text = str(text or "").replace("\r", "")
    Lines = [re.sub(r"[ \t]+", " ", L).strip() for L in Text.split("\n")]
    Text = "\n".join(Lines).strip()
    Text = re.sub(r"\n{3,}", "\n\n", Text)
    if len(Text) > MESSAGE_MAX:
        raise XmasError(f"El mensaje puede tener hasta {MESSAGE_MAX} caracteres.")
    if Text.count("\n") > 6:
        raise XmasError("El mensaje puede tener como mucho 7 líneas.")
    if LINK.search(Text):
        raise XmasError("En el mensaje no van enlaces: la canción tiene su propio sitio.")
    return Text.replace("@everyone", "@\u200beveryone").replace("@here", "@\u200bhere")


def CheckBox(body: dict) -> dict:
    return {"shape": Pick(body.get("shape"), SHAPES, "la forma de la caja"),
            "wrap": Pick(body.get("wrap"), WRAPS, "el papel"),
            "color": Pick(body.get("color"), GIFT_COLORS, "el color de la caja")}


def CheckCoins(value) -> int:
    try:
        Coins = int(str(value if value not in (None, "") else 0).replace(".", ""))
    except (TypeError, ValueError):
        raise XmasError("Las monedas tienen que ser un número.")
    if not 0 <= Coins <= MAX_COINS:
        raise XmasError(f"Puedes meter de 0 a {MAX_COINS} monedas.")
    return Coins
