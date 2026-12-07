"""
The city plan: where every plot, road and landmark is. Pure and deterministic, so the website, the Discord image
and the database always agree on what "xicheng-12" is.

Coordinates are map units (0-100 inside the 3rd ring). The layout follows Beijing: the palace in the middle, the
hutongs (siheyuan) inside the 2nd ring, the neighbourhoods between the 2nd and 3rd rings, and the 4th ring left
empty for later.
"""

from functools import lru_cache

RING2 = (22.0, 22.0, 56.0, 56.0)
RING3 = (6.0, 6.0, 88.0, 88.0)
RING4 = (-10.0, -10.0, 120.0, 120.0)  # future expansion
ROAD = 1.6

PALACE = (43.0, 30.0, 14.0, 22.0)
MOAT = (42.0, 29.0, 16.0, 24.0)
SQUARE = (44.5, 57.0, 11.0, 9.0)
PARK = (44.0, 23.6, 12.0, 4.6)
LAKE = (30.0, 30.0, 10.0, 24.0)
AXIS = (49.2, -12.0, 1.6, 124.0)  # north-south avenue
EAST_WEST = (-12.0, 54.3, 124.0, 1.6)  # Chang'an avenue
TOWERS = [(11.5, 30.0), (11.5, 66.0), (85.5, 32.0), (85.5, 68.0), (24.0, 84.5), (70.0, 84.5), (85.5, 84.5)]
COUNCIL = [(30.8, 31.2), (37.2, 31.2), (30.8, 43.2), (37.2, 43.2), (33.9, 51.4)]  # Consejo Supremo, 5 seats

# kind: "home" counts as the member's one house; "booster" is the extra plot a booster may have.
BARRIOS = {
    "hutongs": {"name": "Hutongs", "kind": "home", "about": "Siheyuan dentro del 2º anillo, junto al palacio"},
    "gulou": {"name": "Torre del Tambor", "kind": "booster", "about": "El barrio de los boosters"},
    "sanlitun": {"name": "Sanlitun", "kind": "home", "about": "Villas para los VIP de pago"},
    "xicheng": {"name": "Xicheng", "kind": "home", "about": "Residencial del oeste"},
    "dongcheng": {"name": "Dongcheng", "kind": "home", "about": "Residencial del este"},
    "fengtai": {"name": "Fengtai", "kind": "home", "about": "Residencial del suroeste"},
    "guomao": {"name": "Guomao", "kind": "home", "about": "Residencial del sureste"},
    # Not on the ground: the apartments inside the 7 Torres Jingshan ("apartment": one per member, besides the house).
    "torres": {"name": "Torres Jingshan", "kind": "apartment", "about": "Apartamentos en las torres"},
    "penthouses": {"name": "Penthouses", "kind": "apartment", "about": "El piso más alto de cada torre"},
}
MAP_BARRIOS = {K: V for K, V in BARRIOS.items() if V["kind"] != "apartment"}
APARTMENTS = 10  # per tower, plus its penthouse
LANDMARKS = {
    "palace": {"name": "Ciudad Prohibida del Sótano", "rect": PALACE},
    "emperor": {"name": "Residencia del Emperador", "rect": (43.6, 30.6, 12.8, 9.0)},
    "museum": {"name": "Museo del servidor", "rect": (43.6, 40.4, 12.8, 11.0)},
    "council": {"name": "Consejo Supremo", "rect": LAKE},
    "plaza": {"name": "Plaza del Sótano", "rect": SQUARE},
    "park": {"name": "Parque Jingshan", "rect": PARK},
}
TOWER_NAME = "Torres Jingshan"


def RingRoads(r):
    x, y, w, h = r
    H = ROAD / 2
    return [(x - H, y - H, w + ROAD, ROAD), (x - H, y + h - H, w + ROAD, ROAD), (x - H, y - H, ROAD, h + ROAD), (x + w - H, y - H, ROAD, h + ROAD)]


def Overlaps(x, y, w, h, r) -> bool:
    return x < r[0] + r[2] and x + w > r[0] and y < r[1] + r[3] and y + h > r[1]


RESERVED = [MOAT, SQUARE, PARK, LAKE, AXIS, EAST_WEST, *RingRoads(RING2), *RingRoads(RING3),
            *[(x - 0.4, y - 0.4, 3.8, 3.8) for x, y in TOWERS]]


def BarrioAt(cx: float, cy: float) -> str | None:
    """Which barrio a point of the map belongs to (None outside the 3rd ring)."""
    if not (RING3[0] < cx < RING3[0] + RING3[2] and RING3[1] < cy < RING3[1] + RING3[3]):
        return None
    if RING2[0] < cx < RING2[0] + RING2[2] and RING2[1] < cy < RING2[1] + RING2[3]:
        return "hutongs"
    if cy < 22:
        return "sanlitun" if cx >= 74 else "gulou"
    if cy < 54.3:
        return "xicheng" if cx < 50 else "dongcheng"
    return "fengtai" if cx < 50 else "guomao"


# (area, step, size, barrios, cap) in the order the concept map was drawn.
FILLS = [
    ((23.3, 23.3, 54, 54), 4.1, 3.1, ("hutongs",), None),
    ((75, 7.4, 19, 14), 4.6, 3.8, ("sanlitun",), 10),
    ((7.4, 7.4, 67, 15), 3.6, 2.7, ("gulou",), 50),
    ((7.4, 7.4, 86, 86), 3.3, 2.5, ("xicheng",), 30),
    ((7.4, 7.4, 86, 86), 3.3, 2.5, ("dongcheng",), 32),
    ((7.4, 7.4, 86, 86), 3.3, 2.5, ("fengtai",), 57),
    ((7.4, 7.4, 86, 86), 3.3, 2.5, ("guomao",), 54),
]


@lru_cache(maxsize=1)
def Plots() -> tuple[dict, ...]:
    """Every plot for sale: {"id", "barrio", "n", "x", "y", "size"}."""
    Out = []
    Inner = RING3
    for (ax, ay, aw, ah), Step, Size, Want, Cap in FILLS:
        Count = 0
        y = ay
        while y + Size <= ay + ah:
            x = ax
            while x + Size <= ax + aw:
                B = BarrioAt(x + Size / 2, y + Size / 2)
                if (B in Want and (Cap is None or Count < Cap)
                        and not any(Overlaps(x - 0.5, y - 0.5, Size + 1, Size + 1, R) for R in RESERVED)
                        and x > Inner[0] + 0.8 and y > Inner[1] + 0.8
                        and x + Size < Inner[0] + Inner[2] - 0.8 and y + Size < Inner[1] + Inner[3] - 0.8):
                    Count += 1
                    Out.append({"id": f"{B}-{Count}", "barrio": B, "n": Count,
                                "x": round(x, 2), "y": round(y, 2), "size": Size})
                x += Step
            y += Step
    return tuple(Out)


@lru_cache(maxsize=1)
def Units() -> tuple[dict, ...]:
    """The apartments: APARTMENTS per tower ("torre2-7") and its penthouse ("torre2-penthouse")."""
    Out = []
    for t, (x, y) in enumerate(TOWERS, 1):
        for k in range(1, APARTMENTS + 1):
            Out.append({"id": f"torre{t}-{k}", "barrio": "torres", "n": k, "tower": t, "x": x, "y": y, "size": 0})
        Out.append({"id": f"torre{t}-penthouse", "barrio": "penthouses", "n": APARTMENTS + 1, "tower": t, "x": x, "y": y, "size": 0})
    return tuple(Out)


@lru_cache(maxsize=1)
def ById() -> dict[str, dict]:
    return {P["id"]: P for P in (*Plots(), *Units())}


def OnMap(plot_id: str) -> bool:
    """A plot on the ground (not an apartment)."""
    return (Plot(plot_id) or {}).get("barrio") in MAP_BARRIOS


def Plot(plot_id: str) -> dict | None:
    return ById().get(str(plot_id))


def Counts() -> dict[str, int]:
    Out = {B: 0 for B in MAP_BARRIOS}
    for P in Plots():
        Out[P["barrio"]] += 1
    return Out


def Layout() -> dict:
    """Everything the website needs to draw the city (static; plots' owners come separately)."""
    return {
        "rings": {"2": RING2, "3": RING3, "4": RING4},
        "road": ROAD,
        "roads": [AXIS, EAST_WEST],
        "moat": MOAT,
        "lake": LAKE,
        "towers": [{"x": x, "y": y, "name": f"{TOWER_NAME} {i + 1}"} for i, (x, y) in enumerate(TOWERS)],
        "council": [{"x": x, "y": y} for x, y in COUNCIL],
        "landmarks": {K: {"name": V["name"], "rect": V["rect"]} for K, V in LANDMARKS.items()},
        "barrios": {K: {"name": V["name"], "kind": V["kind"], "about": V["about"]} for K, V in MAP_BARRIOS.items()},
        "apartments": APARTMENTS,
    }
