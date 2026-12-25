"""
Staff access cards (/credencial): settings and rules. The drawing is in core/credential_card.py.

- Only staff have one. Each level (1-5) is given by some roles; the highest level the member has counts.
- The card's title is the member's highest-placed role among those, cleaned ("MODERADOR SENIOR").
- The Omni card goes to the users in `omni` (the owner), whatever their roles.
- `rubric`: what each level may do, shown under the card with a button.
"""

SETTINGS = {
    "enabled": True,
    "levels": {"1": [], "2": [], "3": [], "4": [], "5": []},  # level -> role ids
    "omni": [],  # user ids with the purple card
    "rubric": {},  # level ("1".."5", "omni") -> text
}

LEVEL_NAMES = {1: "Nivel 1", 2: "Nivel 2", 3: "Nivel 3", 4: "Nivel 4", 5: "Nivel 5"}

RUBRIC = {
    "1": "**Helper.** Da la bienvenida, resuelve dudas en el chat y avisa a moderación de lo que vea. Puede dar avisos verbales. No sanciona.",
    "2": "**Moderador.** Atiende reportes y tickets de soporte, aísla y lleva a cuarentena, y registra las sanciones según la guía.",
    "3": "**Moderador Senior / Supervisor.** Todo lo anterior, más sanciones mayores, revisión de casos dudosos y supervisión de helpers y moderadores.",
    "4": "**Vicedirector / Director.** Dirige su departamento: organiza al equipo, propone ascensos y decide los casos graves.",
    "5": "**Shōgun / Consejo Supremo.** Decisiones finales del servidor: postulaciones, ascensos, notas del staff y casos inapelables.",
    "omni": "Acceso total.",
}

# El Sótano Social: the posts the owner asked for.
SEEDS = {
    1277841018825478164: {
        "levels": {
            "1": [1457218842383351920],  # Helper
            "2": [1397259386992197844],  # Moderador
            "3": [1397259440352395345, 1397259500125425675],  # Moderador Senior, Supervisor
            "4": [1397259582438510642, 1397259699052609720],  # Fuku-Bugyō (vicedirector), Kanbu-Bugyō (director)
            "5": [1396954583686844477, 1396954670592950384],  # Shōgun, Consejo Supremo
        },
        "omni": [916770626356781087],
    }
}


def Effective(guild_id: int, s: dict) -> dict:
    """Saved settings, with the server's seeds where nothing was chosen yet."""
    Out = {**SETTINGS, **s}
    Seed = SEEDS.get(guild_id, {})
    Levels = {K: list((s.get("levels") or {}).get(K) or []) for K in SETTINGS["levels"]}
    for K, V in (Seed.get("levels") or {}).items():
        if not Levels.get(K):
            Levels[K] = V
    Out["levels"] = Levels
    if not Out.get("omni"):
        Out["omni"] = Seed.get("omni", [])
    return Out


def Level(role_ids: set[int], user_id: int, s: dict):
    """'omni', 1-5, or None (not staff)."""
    if user_id in set(s.get("omni") or []):
        return "omni"
    Best = None
    for K, Ids in (s.get("levels") or {}).items():
        if set(Ids) & role_ids:
            Best = max(Best or 0, int(K))
    return Best


def TitleRole(roles, s: dict):
    """The member's highest-placed role among the card roles (roles: objects with id and position)."""
    Ids = {I for V in (s.get("levels") or {}).values() for I in V}
    Mine = [R for R in roles if R.id in Ids]
    return max(Mine, key=lambda R: R.position) if Mine else None


def Rubric(s: dict, level) -> str:
    Key = str(level)
    return (s.get("rubric") or {}).get(Key) or RUBRIC.get(Key, "")
