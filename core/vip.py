"""
VIP tiers (Ícono, Estrella, Leyenda): Ko-fi gives and takes the tier roles; LOJI makes the perks real.

- Perks per tier (TIERS): a custom role shared with N people, the Histórico role for N people (Leyenda), a voice
  channel in the VIP category (temporary for Ícono, permanent from Estrella), an auto reaction/reply when someone
  mentions them (Leyenda), an economy multiplier, coins every 30 days and pets of their choice (picked once, kept).
- Estrella and Leyenda also count as boosters for the booster perks (gacha luck, icons and colors panels).
- Losing (or lowering) the tier: 3 days of margin (Ko-fi payments can bounce) before anything is removed. Then the
  extras go: the last people added to the shared roles first, the custom role and the permanent channel if no tier.
- Gifts (Tenno credential): the tier role for N days; LOJI takes it away when they're over.

Everything here is pure (no Discord), so it can be tested.
"""

from datetime import datetime, timedelta, timezone

MEMBERS = "vip_members"  # one document per member who has (or had) a tier: "<guild>:<user>"
ORDER = ("icono", "estrella", "leyenda")
GRACE = timedelta(days=3)
MONTH = timedelta(days=30)
MENTION_COOLDOWN = 60  # seconds, per person mentioned and channel

TIERS = {
    "icono": {"name": "Ícono", "emoji": ":ESS_cuentas:", "price": "$3.99 al mes", "share": 10, "historic": 0,
              "multiplier": 1.5, "coins": 1500, "pets": 1, "voice": "temp", "booster": False, "mention": False},
    "estrella": {"name": "Estrella", "emoji": ":ESS_sello:", "price": "$7.99 al mes", "share": 13, "historic": 0,
                 "multiplier": 2.0, "coins": 5000, "pets": 2, "voice": "perm", "booster": True, "mention": False},
    "leyenda": {"name": "Leyenda", "emoji": ":ESS_cohete:", "price": "$14.99 al mes", "share": 16, "historic": 8,
                "multiplier": 3.0, "coins": 7500, "pets": 3, "voice": "perm", "booster": True, "mention": True},
}

TEXTS = {
    "icono": (
        "Tu nombre en lo más alto de la lista, con un rol hecho completamente a tu medida y el control de dárselo a "
        "quien tú quieras. El primer escalón para quienes quieren dejar huella en el sótano.\n\n"
        ":ESS_staff: **Estatus y rol**\n"
        "✦ Rol Ícono destacado en la lista de miembros\n"
        "✦ Rol 100% personalizado (nombre, ícono y color), compartible con hasta 10 miembros\n"
        "✦ Das y quitas tu rol a quien quieras\n"
        "✦ Canal de voz personalizado en categoría exclusiva\n\n"
        ":ESS_sello: **Economía**\n"
        "✦ 1.5x de ingresos en la economía del servidor\n"
        "✦ 1 mascota de tu elección en la economía\n"
        "✦ 1.500 monedas cada mes\n\n"
        ":ESS_voz: **Extras**\n"
        "✦ Uso del panel de voz en los VC\n"
        "✦ A medida que el servidor crezca, se desbloquearán más beneficios ✦"
    ),
    "estrella": (
        "Ya no solo tienes un lugar en el sótano; el sótano gira un poco en torno a ti. Más economía, más control y "
        "acceso directo a quienes lo manejan todo.\n\n"
        ":ESS_staff: **Estatus y rol**\n"
        "✦ Rol Estrella destacado en la lista de miembros\n"
        "✦ Rol 100% personalizado (nombre, ícono y color), compartible con hasta 13 miembros\n"
        "✦ Das y quitas tu rol a quien quieras\n"
        "✦ Canal de voz personalizado permanente en categoría exclusiva\n"
        "✦ Rol de inmunidad antiban para 3 miembros\n\n"
        ":ESS_sello: **Economía**\n"
        "✦ 2x de ingresos en la economía del servidor\n"
        "✦ 2 mascotas de tu elección en la economía\n"
        "✦ 5.000 monedas cada mes\n\n"
        ":ESS_cohete: **Extras**\n"
        "✦ Todas las ventajas de Ícono y booster, mejoradas\n"
        "✦ A medida que el servidor crezca, se desbloquearán más beneficios ✦"
    ),
    "leyenda": (
        "El techo del Sótano. Quien lo alcanza no solo tiene todo lo demás desbloqueado: tiene la última palabra sobre "
        "su propio rol, acceso a donde nadie más entra, y un lugar que la comunidad va a recordar.\n\n"
        ":ESS_staff: **Estatus y rol**\n"
        "✦ Rol Leyenda destacado en la lista de miembros\n"
        "✦ Rol personalizado para tus amigos: nombre, ícono y color (hasta 16 personas)\n"
        "✦ Das y quitas tu rol a quien quieras\n"
        "✦ Canal de voz permanente en categoría exclusiva\n"
        "✦ Rol de inmunidad antiban para 8 miembros\n"
        "✦ Rol Histórico con permisos de imagen para 8 miembros\n\n"
        ":ESS_voz: **Poder en el servidor**\n"
        "✦ Reacción y respuesta automática personalizadas cuando te mencionan\n"
        "✦ Silenciar y quitar el silencio a otros en llamadas\n"
        "✦ Acceso al momento a cámara y transmisión\n"
        "✦ Contacto directo y atención prioritaria de los dueños\n\n"
        ":ESS_sello: **Economía**\n"
        "✦ 3x de ingresos y monedas en la economía del servidor\n"
        "✦ 7.500 monedas cada mes y 3 mascotas de tu elección\n"
        "✦ Todas las ventajas de Estrella, mejoradas"
    ),
}

SETTINGS = {
    # Tier roles (Ko-fi gives and takes them).
    "role_icono": None, "role_estrella": None, "role_leyenda": None,
    "anchor": None,  # custom roles are placed right below this role
    "historic_role": None,  # the Histórico role (Leyenda shares it)
    "category": None,  # where the VIP voice channels go
    "temp_minutes": 5,  # an empty temporary (Ícono) channel is deleted after this
    # The shop message.
    "channel": None, "message_id": None,
    "kofi": "https://ko-fi.com/sotanosocial/tiers",  # link of the Ko-fi page (the buttons)
    "banner": "",
    "title": "## :ESS_moneda: Tienda del Sótano",
    "text": "Apoya al servidor y desbloquea ventajas exclusivas. Los roles se dan y se quitan solos con tu suscripción de **Ko-fi**.",
    "footer": "-# ✦ Los beneficios se activan al momento. Si cancelas, tienes 3 días de margen antes de perder tu rol personalizado ✦",
    "color": "#BBA896",
    "banner_icono": "https://cdn.imgchest.com/files/b361cb6bbb61.png",
    "banner_estrella": "https://cdn.imgchest.com/files/17939ded0bc4.png",
    "banner_leyenda": "https://cdn.imgchest.com/files/3508e32853c4.png",
    "price_icono": "", "price_estrella": "", "price_leyenda": "",  # empty = the tier's price
    "color_icono": "#BBA896", "color_estrella": "#E3C567", "color_leyenda": "#960C12",
    "text_icono": TEXTS["icono"], "text_estrella": TEXTS["estrella"], "text_leyenda": TEXTS["leyenda"],
}


def Now() -> datetime:
    return datetime.now(timezone.utc)


def Aware(dt):
    return dt.replace(tzinfo=timezone.utc) if dt is not None and dt.tzinfo is None else dt


def Rank(tier: str | None) -> int:
    return ORDER.index(tier) + 1 if tier in ORDER else 0


def TierRoles(settings: dict) -> dict[int, str]:
    """role id -> tier, for the tier roles that are set."""
    return {settings[f"role_{T}"]: T for T in ORDER if settings.get(f"role_{T}")}


def Highest(role_ids, settings: dict) -> str | None:
    """The best tier among a member's roles (None = no tier)."""
    Roles = TierRoles(settings)
    Tiers = [Roles[R] for R in role_ids if R in Roles]
    return max(Tiers, key=Rank) if Tiers else None


def Effective(doc: dict, current: str | None, now: datetime) -> tuple[str | None, datetime | None, bool]:
    """(tier whose perks they keep, when they dropped (None = not dropping), whether the margin just ran out).
    Going up (or staying) applies at once; going down waits GRACE, in case the role comes back."""
    Stored = doc.get("tier")
    if Rank(current) >= Rank(Stored):
        return current, None, False
    Dropped = Aware(doc.get("dropped_at")) or now
    if now - Dropped >= GRACE:
        return current, None, True
    return Stored, Dropped, False


def Trim(people: list[int], limit: int) -> tuple[list[int], list[int]]:
    """(kept, removed): over the limit, the last ones added go first."""
    Limit = max(0, int(limit))
    return list(people[:Limit]), list(people[Limit:])


def CoinsDue(doc: dict, tier: str | None, now: datetime) -> bool:
    if not tier:
        return False
    Last = Aware(doc.get("coins_at"))
    return Last is None or now - Last >= MONTH


def PetsLeft(doc: dict, tier: str | None) -> int:
    """Pets of their choice still to pick: the tier's number minus the ones already picked (picks are forever)."""
    if not tier:
        return 0
    return max(0, TIERS[tier]["pets"] - len(doc.get("pets") or []))


def GiftDue(doc: dict, now: datetime) -> bool:
    Gift = doc.get("gift") or {}
    return bool(Gift.get("until")) and now >= Aware(Gift["until"])


def ParseColor(text: str | None) -> int | None:
    """'#AABBCC' / 'aabbcc' -> int; None when empty; ValueError when it isn't a color."""
    Value = (text or "").strip().lstrip("#")
    if not Value:
        return None
    if len(Value) != 6:
        raise ValueError("color")
    return int(Value, 16)


def AnchorPosition(anchor_position: int | None, top: int) -> int | None:
    """Where a new custom role goes: right below the anchor role, and never at or above LOJI's top role."""
    if not anchor_position:
        return None
    return max(1, min(anchor_position - 1, top - 1))


# ---------------- in-memory view of the tier roles (for the economy, which can't wait for the database) ----------------

_roles: dict[int, dict[int, str]] = {}


def Remember(guild_id: int, settings: dict):
    _roles[guild_id] = TierRoles(settings)


def MemberTier(member) -> str | None:
    """The tier a member wears right now (from the cached tier roles)."""
    Roles = _roles.get(getattr(getattr(member, "guild", None), "id", 0)) or {}
    Tiers = [Roles[R.id] for R in getattr(member, "roles", []) or [] if R.id in Roles]
    return max(Tiers, key=Rank) if Tiers else None


def Multiplier(member) -> float:
    Tier = MemberTier(member)
    return TIERS[Tier]["multiplier"] if Tier else 1.0


def BoosterPerks(member) -> bool:
    """Estrella and Leyenda count as boosters for the booster perks."""
    Tier = MemberTier(member)
    return bool(Tier and TIERS[Tier]["booster"])
