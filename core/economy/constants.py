"""Economy defaults and limits. Everything here can be overridden per guild in eco_config."""

from dataclasses import dataclass

MODULE = "Economy"

# Collections
USERS = "eco_users"
CONFIG = "eco_config"
LEDGER = "eco_ledger"
ITEMS = "eco_items"
INVENTORY = "eco_inventory"
EFFECTS = "eco_effects"
CODES = "eco_codes"
CODE_USES = "eco_code_uses"
QUESTS = "eco_quests"
QUEST_PROGRESS = "eco_quest_progress"
SPECIES = "eco_pet_species"
PETS = "eco_pets"
STATE = "eco_state"
STATS_DAILY = "eco_stats_daily"
BANNERS = "eco_banners"
PITY = "eco_pity"
PULLS = "eco_pulls"
MARCHA = "eco_marcha"

# Discord select menus hold at most 25 options, so these are capped there.
MAX_ITEMS = 25
MAX_CODES = 25
MAX_QUESTS = 25
MAX_BUY_AT_ONCE = 100
# Species get one select per rarity, so 25 per rarity (100 in total).
MAX_SPECIES_PER_RARITY = 25
MAX_SPECIES = 4 * MAX_SPECIES_PER_RARITY
# Pet menus show the 25 with most XP; /mascota activar searches all of them.
MAX_PETS = 100
MAX_BANNERS = 25
MAX_POOL = 25
PULL_HISTORY_DAYS = 90

# Item types
ROLE = "role"
CONSUMABLE = "consumable"
COLLECTIBLE = "collectible"
ITEM_TYPES = {ROLE: "🎭 Rol", CONSUMABLE: "🧪 Consumible", COLLECTIBLE: "💎 Coleccionable"}

# What a consumable boosts (also used by pets later)
BOOSTS = {
    "work": "💼 Ganancias de /trabajar",
    "daily": "🎁 Ganancias de /diario",
    "chat": "💬 Ganancias por chatear",
}

# Quest objectives
OBJECTIVES = {
    "messages": "💬 Mensajes pagados en el chat",
    "work": "💼 Veces usando /trabajar",
    "daily": "🎁 Veces reclamando /diario",
    "spend": "🛒 Créditos gastados en la tienda",
    "buy": "📦 Items comprados",
    "pay": "💸 Créditos enviados con /pagar",
    "play": "🎲 Partidas jugadas (casino)",
    "gacha": "🎰 Tiradas en el gacha",
    "voice": "🎙️ Minutos en voz",
    "supporter": "🏷️ Llevar el tag o la vanity",
    "boost": "💎 Boostear el servidor",
}
# Objectives that are a state, not a count: claimable while it's true, once per account.
CONDITIONS = {"supporter", "boost"}
QUEST_PERIODS = {"daily": "📅 Diaria", "weekly": "🗓️ Semanal", "once": "⭐ Única"}

# Rarities (shared with the gacha). Perk = base + per_level * (level - 1).
RARITIES = {
    "common": {"label": "Común", "stars": "⭐", "color": 0x95A5A6, "base": 0.03, "per_level": 0.003},
    "rare": {"label": "Rara", "stars": "⭐⭐", "color": 0x3498DB, "base": 0.05, "per_level": 0.005},
    "epic": {"label": "Épica", "stars": "⭐⭐⭐", "color": 0x9B59B6, "base": 0.08, "per_level": 0.007},
    "legendary": {"label": "Legendaria", "stars": "⭐⭐⭐⭐", "color": 0xF1C40F, "base": 0.12, "per_level": 0.010},
}

# Pet archetypes: which bonus they give, and how strong compared to the rarity table.
ARCHETYPES = {
    "farmer": {"label": "🌾 Farmeador", "bonus": "work", "scale": 1.0, "perk": "extra en /trabajar"},
    "talker": {"label": "🗣️ Charlatán", "bonus": "chat", "scale": 1.0, "perk": "extra por chatear"},
    "lucky": {"label": "🍀 Suertudo", "bonus": "luck", "scale": 0.4, "perk": "más suerte en el casino"},
    "saver": {"label": "💰 Ahorrador", "bonus": "discount", "scale": 0.6, "perk": "de descuento en tienda y comisiones"},
    # Its perk is paid as credits over time: +10% = 10% of pets.income_base per day.
    "earner": {"label": "💸 Rentista", "bonus": "income", "scale": 1.0, "perk": "créditos al día (/mascota cobrar)"},
}

# Ledger kinds: money entering the economy, leaving it, or moving between users.
CREATED = "created"
DESTROYED = "destroyed"
TRANSFER = "transfer"
BET = "bet"  # casino: money in
PAYOUT = "payout"  # casino: money out
BANK = "bank"  # moving money between wallet and bank (doesn't change the total)

HOUR = 3600
DAY = 24 * HOUR

DEFAULT_CONFIG: dict = {
    "currency": {"name": "Créditos", "emoji": "🪙"},
    "work": {"min": 50, "max": 150, "cooldown": HOUR},
    "daily": {
        "base": 200,
        "streak_bonus": 25,
        "max_streak_days": 7,
        "cooldown": 20 * HOUR,
        "grace": 48 * HOUR,
    },
    "transfer": {"min": 10, "brackets": [[0, 5.0], [1_000, 8.0], [10_000, 12.0], [50_000, 15.0]]},
    "leaderboard": {"page_size": 10},
    "activity": {
        "channels": [],
        "welcome_dm": True,  # DM once when someone first reaches welcome_at from chatting
        "welcome_at": 150,
        "streak_reminder": True,  # DM when a chat streak is about to be lost
        "min": 5,
        "max": 15,
        "cooldown": 60,
        "min_length": 8,
        "similarity": 0.85,
        "history": 5,
        "flood_count": 6,
        "flood_window": 10,
        "max_strikes": 4,
        "strike_window": 600,
        "block": 30 * 60,
        "soft_cap": 600,
        "hard_cap": 1000,
        "diminish": 0.5,
        "streak_messages": 10,
        "streak_step": 0.05,
        "max_multiplier": 1.5,
        "utc_offset": -5,
        "react_streak": True,
    },
    "voice": {"enabled": False, "per_minute": 2, "daily_cap": 300, "min_members": 2},
    "bonuses": {"max": 1.0},
    "pets": {
        "max_level": 30,
        "xp_base": 40,
        "xp_per_level": 20,
        "hunger_decay": 2.0,
        "happiness_decay": 1.5,
        "food_price": 60,
        "food_amount": 35,
        "play_price": 40,
        "play_amount": 30,
        "care_cooldown": 30 * 60,
        "xp_care_percent": 0.05,
        "income_base": 800,  # a Rentista with +10% makes 10% of this per day (~what an active player earns working)
        "income_max_hours": 24,  # uncollected income stops growing after this  # each feed/play gives this share of the current level
        "xp_work": 5,
        "xp_daily": 10,
        "xp_message": 1,
        "xp_game": 2,
        "xp_duplicate": 150,
        "evolve_price": 2500,
        # Selling a pet back to LOJI: about 45% of what that rarity costs on average in the gacha (250 a pull),
        # +2% per level (the care it took costs far more, so it never pays to raise pets to sell them).
        "sell_common": 150,
        "sell_rare": 550,
        "sell_epic": 900,
        "sell_legendary": 4000,
        "sell_per_level": 0.02,
        # A repeated pet comes as a card: give it to the pet (xp_duplicate XP) or sell it for this share of the pet's price.
        "card_percent": 0.4,
        "max_luck": 0.15,
        "max_discount": 0.25,
    },
    "gacha": {
        "cost": 200,
        "cooldown": 8,
        "rate_legendary": 0.006,
        "rate_epic": 0.051,
        "rate_rare": 0.20,
        "soft_pity": 74,
        "soft_step": 0.06,
        "hard_pity": 90,
        "epic_pity": 10,
        "featured_chance": 0.5,
    },
    "casino": {
        # Max bets are about a week of an active player's income; the biggest prizes are capped
        # so one lucky round can't break the economy (see docs/economia.md).
        # Nerfed hard: it was the easiest game to farm with low auto cash-outs.
        "crash": {"min": 50, "max": 3_000, "cooldown": 20, "edge": 0.12, "max_multiplier": 20},
        "slots": {"min": 20, "max": 5_000, "cooldown": 5, "edge": 0.10},
        # Same reels and paytable as slots, animated; a bit better odds since each spin takes longer.
        "deluxe": {"min": 50, "max": 5_000, "cooldown": 8, "edge": 0.08},
        # La Larga Marcha: a skill game, so its prizes are fixed (core/economy/marcha.py) and
        # a daily limit stops good players from farming it. "edge" isn't used.
        "marcha": {"min": 100, "max": 3_000, "cooldown": 5, "edge": 0.0, "daily_limit": 5},
        "coinflip": {"min": 20, "max": 20_000, "cooldown": 3, "edge": 0.02},
        # Classic payouts (x2, blackjack x2.5): the rules alone give the house ~1.4% (~5% playing badly).
        # Any edge set here is taken from the winnings on top of that.
        "blackjack": {"min": 50, "max": 20_000, "cooldown": 5, "edge": 0.0},
        "roulette": {"min": 20, "max": 20_000, "cooldown": 5, "edge": 0.027},
        "mines": {"min": 50, "max": 10_000, "cooldown": 5, "edge": 0.03, "max_multiplier": 100},
        "hilo": {"min": 50, "max": 10_000, "cooldown": 5, "edge": 0.03, "max_multiplier": 100},
        "race": {"min": 20, "max": 10_000, "cooldown": 10, "edge": 0.04},
    },
    # One switch to cap every casino bet (stops people burning their savings in one go).
    "casino_limit": {"enabled": True, "max": 3_000},
    "inflation": {
        "enabled": True,
        "active_days": 14,
        "interval_hours": 6,
        "target_per_user": 25_000,
        "elasticity": 0.5,
        "max_step": 0.05,
        "min": 0.5,
        "max": 3.0,
        "gacha": True,
    },
    "shop": {"demand_step": 0.02, "demand_half_life": 24, "demand_max": 1.0},
    "bank": {"enabled": False, "interest": 0.002, "interest_cap": 100_000, "withdraw_fee": 0.01},
    "booster": {"enabled": True, "multiplier": 1.3, "gacha_luck": 0.5, "reward": 500},
}

# How often the economy task runs (inflation checks, daily snapshot, bank interest).
ECONOMY_TICK_MINUTES = 10
STATS_DAYS = 14

# Casino games: name shown to players.
GAMES = {
    "crash": "🚀 Crash",
    "slots": "🎰 Slots",
    "deluxe": "🎰✨ Tragamonedas de lujo",
    "coinflip": "🪙 Moneda",
    "blackjack": "🃏 Blackjack",
    "roulette": "🎡 Ruleta",
    "mines": "💣 Mines",
    "hilo": "🔼 Mayor o menor",
    "race": "🏇 Carrera",
}
# The subcommand that plays each game.
GAME_COMMANDS = {
    "crash": "crash", "slots": "slots", "deluxe": "tragamonedas", "coinflip": "moneda", "blackjack": "blackjack",
    "roulette": "ruleta", "mines": "mines", "hilo": "mayormenor", "race": "carrera",
}

# How often voice time is paid (the task interval).
VOICE_TICK_MINUTES = 5

MODULE_CACHE_SECONDS = 60


@dataclass(frozen=True)
class Setting:
    """An admin-editable config value."""

    section: str
    path: str
    label: str
    kind: type
    minimum: float = 0
    maximum: float = 0
    help: str = ""


SECTIONS = {
    "general": "💳 General y pagos",
    "work": "💼 Trabajar y diario",
    "activity": "💬 Pago por chat",
    "antispam": "🛡️ Anti-spam",
    "voice": "🔊 Pago por voz",
    "pets": "🐾 Mascotas",
    "gacha": "🎰 Gacha",
    "casino": "🎲 Casino",
    "casino2": "🎲 Casino 2",
    "economy": "📈 Inflación, demanda y banco",
    "booster": "💎 Boosters",
    "marcha": "🃏 La Larga Marcha",
}

SETTINGS: list[Setting] = [
    Setting("general", "currency.name", "Nombre de la moneda", str, 1, 32),
    Setting("general", "currency.emoji", "Emoji de la moneda", str, 1, 64),
    Setting("general", "transfer.min", "Pagar: mínimo", int, 1, 1_000_000),
    Setting("general", "transfer.brackets", "Pagar: impuesto por tramos", list, 0, 0,
            "desde:porcentaje, ej. 0:5, 1000:8, 10000:12"),
    Setting("general", "leaderboard.page_size", "Top: usuarios por página", int, 5, 25),
    Setting("general", "bonuses.max", "Tope de bonificaciones (1 = +100%)", float, 0, 10,
            "Lo máximo que suman todos los boosts juntos."),
    Setting("work", "work.min", "Trabajar: mínimo", int, 0, 1_000_000),
    Setting("work", "work.max", "Trabajar: máximo", int, 0, 1_000_000),
    Setting("work", "work.cooldown", "Trabajar: espera (segundos)", int, 0, 7 * DAY),
    Setting("work", "daily.base", "Diario: base", int, 0, 1_000_000),
    Setting("work", "daily.streak_bonus", "Diario: extra por día de racha", int, 0, 1_000_000),
    Setting("work", "daily.max_streak_days", "Diario: racha máxima que suma", int, 1, 365),
    Setting("work", "daily.cooldown", "Diario: espera (segundos)", int, HOUR, 7 * DAY),
    Setting("work", "daily.grace", "Diario: tiempo antes de perder racha (s)", int, HOUR, 14 * DAY,
            "Debe ser mayor que la espera del diario."),
    Setting("activity", "activity.welcome_dm", "MD de bienvenida al juntar monedas (sí/no)", bool,
            help="Una sola vez por persona, cuando junta sus primeras monedas chateando."),
    Setting("activity", "activity.welcome_at", "MD de bienvenida: a partir de", int, 1, 10_000_000),
    Setting("activity", "activity.streak_reminder", "Avisar antes de perder la racha de chat (sí/no)", bool,
            help="Si pasan 24 h desde que completó su racha y aún no la renovó, le escribe por MD."),
    Setting("activity", "activity.min", "Por mensaje: mínimo", int, 0, 100_000),
    Setting("activity", "activity.max", "Por mensaje: máximo", int, 0, 100_000),
    Setting("activity", "activity.cooldown", "Espera entre pagos (segundos)", int, 5, DAY),
    Setting("activity", "activity.soft_cap", "Tope diario suave", int, 0, 10_000_000,
            "Pasado este tope se paga menos."),
    Setting("activity", "activity.diminish", "Multiplicador tras tope suave (0-1)", float, 0, 1),
    Setting("activity", "activity.hard_cap", "Tope diario máximo", int, 0, 10_000_000),
    Setting("activity", "activity.streak_messages", "Racha: mensajes pagados por día", int, 1, 1000),
    Setting("activity", "activity.streak_step", "Racha: extra por día (0.05 = +5%)", float, 0, 1),
    Setting("activity", "activity.max_multiplier", "Racha: multiplicador máximo", float, 1, 10),
    Setting("activity", "activity.utc_offset", "Zona horaria (UTC, ej. -5)", int, -12, 14,
            "A qué hora cambia el día para las rachas."),
    Setting("activity", "activity.react_streak", "Reaccionar 🔥 al cumplir la racha", bool),
    Setting("antispam", "activity.min_length", "Longitud mínima (letras/números)", int, 1, 200),
    Setting("antispam", "activity.similarity", "Parecido para contar repetido (0-1)", float, 0.5, 1),
    Setting("antispam", "activity.history", "Mensajes recientes a comparar", int, 1, 20),
    Setting("antispam", "activity.flood_count", "Flood: mensajes...", int, 2, 50),
    Setting("antispam", "activity.flood_window", "...en estos segundos", int, 1, 120),
    Setting("antispam", "activity.max_strikes", "Avisos antes de bloquear", int, 1, 50),
    Setting("antispam", "activity.strike_window", "Ventana de avisos (segundos)", int, 10, DAY),
    Setting("antispam", "activity.block", "Duración del bloqueo (segundos)", int, 10, 7 * DAY),
    Setting("voice", "voice.enabled", "Pagar por estar en voz", bool),
    Setting("voice", "voice.per_minute", "Créditos por minuto", int, 0, 10_000),
    Setting("voice", "voice.daily_cap", "Tope diario por voz", int, 0, 10_000_000),
    Setting("voice", "voice.min_members", "Mínimo de personas en el canal", int, 1, 25),
    Setting("pets", "pets.max_level", "Nivel máximo", int, 1, 100),
    Setting("pets", "pets.food_price", "Precio de la comida", int, 0, 1_000_000),
    Setting("pets", "pets.food_amount", "Hambre que quita la comida (0-100)", int, 1, 100),
    Setting("pets", "pets.play_price", "Precio de jugar", int, 0, 1_000_000),
    Setting("pets", "pets.play_amount", "Felicidad que da jugar (0-100)", int, 1, 100),
    Setting("pets", "pets.care_cooldown", "Espera entre cuidados (segundos)", int, 0, DAY),
    Setting("pets", "pets.hunger_decay", "Hambre que pierde por hora", float, 0, 100),
    Setting("pets", "pets.happiness_decay", "Felicidad que pierde por hora", float, 0, 100),
    Setting("pets", "pets.income_base", "Rentista: créditos al día por +100%", int, 0, 10_000_000,
            "Una Rentista con +10% genera el 10% de esto al día. 800 ≈ lo que alguien activo gana trabajando."),
    Setting("pets", "pets.income_max_hours", "Rentista: horas máximas sin cobrar", int, 1, 24 * 7,
            "Lo que no se cobra deja de acumularse después de estas horas."),
    Setting("pets", "pets.xp_care_percent", "XP por cuidarla (0.05 = 5% del nivel)", float, 0, 1,
            "Porcentaje del XP que pide su nivel actual; así vale lo mismo en nivel 1 que en nivel 29."),
    Setting("pets", "pets.xp_work", "XP cuando trabajas", int, 0, 10_000),
    Setting("pets", "pets.xp_daily", "XP cuando reclamas el diario", int, 0, 10_000),
    Setting("pets", "pets.xp_message", "XP por mensaje pagado", int, 0, 10_000),
    Setting("pets", "pets.xp_duplicate", "XP por carta repetida que le das", int, 0, 1_000_000),
    Setting("pets", "pets.evolve_price", "Precio de evolucionar", int, 0, 10_000_000),
    Setting("pets", "pets.sell_common", "Venta a LOJI: común", int, 0, 10_000_000),
    Setting("pets", "pets.sell_rare", "Venta a LOJI: rara", int, 0, 10_000_000),
    Setting("pets", "pets.sell_epic", "Venta a LOJI: épica", int, 0, 10_000_000),
    Setting("pets", "pets.sell_legendary", "Venta a LOJI: legendaria", int, 0, 10_000_000),
    Setting("pets", "pets.sell_per_level", "Venta: extra por nivel (0.02 = 2%)", float, 0, 1),
    Setting("pets", "pets.card_percent", "Cartas repetidas: parte del precio de venta (0.4 = 40%)", float, 0, 1),
    Setting("pets", "pets.max_luck", "Tope de suerte (0.15 = 15%)", float, 0, 1),
    Setting("pets", "pets.max_discount", "Tope de descuento (0.25 = 25%)", float, 0, 0.9),
    Setting("gacha", "gacha.cost", "Precio por tirada (banners nuevos)", int, 1, 10_000_000),
    Setting("gacha", "gacha.cooldown", "Espera entre tiradas (segundos)", int, 3, 3600,
            "Mínimo 3 para no chocar con los límites de Discord."),
    Setting("gacha", "gacha.rate_legendary", "Prob. legendaria (0.006 = 0.6%)", float, 0, 0.5),
    Setting("gacha", "gacha.rate_epic", "Prob. épica (0.051 = 5.1%)", float, 0, 0.9),
    Setting("gacha", "gacha.rate_rare", "Prob. rara (0.2 = 20%)", float, 0, 0.95),
    Setting("gacha", "gacha.soft_pity", "Soft pity: desde la tirada nº", int, 1, 1000),
    Setting("gacha", "gacha.soft_step", "Soft pity: prob. extra por tirada", float, 0, 1),
    Setting("gacha", "gacha.hard_pity", "Hard pity: legendaria segura en la nº", int, 1, 1000),
    Setting("gacha", "gacha.epic_pity", "Épica (o mejor) segura cada X", int, 1, 100),
    Setting("gacha", "gacha.featured_chance", "50/50: prob. de que salga la destacada", float, 0, 1),
    *[
        S
        for Section, Game, Label in (
            ("casino", "crash", "Crash"),
            ("casino", "slots", "Slots"),
            ("casino", "coinflip", "Moneda"),
            ("casino", "blackjack", "Blackjack"),
            ("casino2", "roulette", "Ruleta"),
            ("casino2", "mines", "Mines"),
            ("casino2", "hilo", "Mayor o menor"),
            ("casino2", "race", "Carrera"),
            ("casino2", "deluxe", "Tragamonedas de lujo"),
        )
        for S in (
            Setting(Section, f"casino.{Game}.min", f"{Label}: apuesta mínima", int, 1, 10_000_000),
            Setting(Section, f"casino.{Game}.max", f"{Label}: apuesta máxima", int, 1, 100_000_000),
            Setting(Section, f"casino.{Game}.cooldown", f"{Label}: espera (segundos)", int, 0, 3600),
            Setting(Section, f"casino.{Game}.edge", f"{Label}: ventaja casa (0.03 = 3%)", float, 0, 0.5),
        )
    ],
    Setting("marcha", "casino.marcha.min", "Marcha: entrada mínima", int, 1, 10_000_000),
    Setting("marcha", "casino.marcha.max", "Marcha: entrada máxima", int, 1, 100_000_000),
    Setting("marcha", "casino.marcha.daily_limit", "Marcha: partidas por día", int, 1, 100,
            "Es un juego de habilidad: el límite evita que alguien muy bueno lo farmee."),
    Setting("marcha", "casino.marcha.cooldown", "Marcha: espera entre partidas (s)", int, 0, 3600),
    Setting("casino", "casino_limit.enabled", "Límite global de apuesta (sí/no)", bool,
            help="Si está activo, ningún juego deja apostar más que el límite global."),
    Setting("casino", "casino_limit.max", "Límite global: apuesta máxima", int, 1, 100_000_000),
    Setting("casino", "casino.crash.max_multiplier", "Crash: multiplicador máximo", int, 2, 1000),
    Setting("casino2", "casino.mines.max_multiplier", "Mines: multiplicador máximo", int, 2, 1000,
            "Al llegar, cobra solo. Sin tope, una racha imposible pagaría miles de millones."),
    Setting("casino2", "casino.hilo.max_multiplier", "Mayor o menor: multiplicador máximo", int, 2, 1000,
            "Al llegar, cobra solo."),
    Setting("economy", "inflation.enabled", "Inflación activada", bool),
    Setting("economy", "inflation.target_per_user", "Dinero 'normal' por usuario activo", int, 100, 100_000_000,
            "Si cada activo tiene más que esto de media, los precios suben."),
    Setting("economy", "inflation.active_days", "Activo = jugó en los últimos X días", int, 1, 90),
    Setting("economy", "inflation.interval_hours", "Revisar la inflación cada X horas", int, 1, 168),
    Setting("economy", "inflation.max_step", "Cambio máximo por revisión (0.05 = 5%)", float, 0, 0.5),
    Setting("economy", "inflation.elasticity", "Sensibilidad (0.5 = moderada)", float, 0, 2),
    Setting("economy", "inflation.min", "Multiplicador mínimo de precios", float, 0.1, 1),
    Setting("economy", "inflation.max", "Multiplicador máximo de precios", float, 1, 20),
    Setting("economy", "inflation.gacha", "La inflación afecta al gacha", bool),
    Setting("economy", "shop.demand_step", "Demanda: subida por compra (0.02 = 2%)", float, 0, 1),
    Setting("economy", "shop.demand_half_life", "Demanda: la subida se reduce a la mitad en X h", int, 1, 720),
    Setting("economy", "shop.demand_max", "Demanda: subida máxima (1 = +100%)", float, 0, 10),
    Setting("economy", "bank.enabled", "Banco activado", bool),
    Setting("economy", "bank.interest", "Banco: interés diario (0.002 = 0.2%)", float, 0, 0.05),
    Setting("economy", "bank.interest_cap", "Banco: máximo que genera interés", int, 0, 1_000_000_000),
    Setting("economy", "bank.withdraw_fee", "Banco: comisión al retirar (0.01 = 1%)", float, 0, 0.5),
    Setting("booster", "booster.enabled", "Beneficios para boosters", bool),
    Setting("booster", "booster.multiplier", "Multiplicador de ganancias (1.3 = x1.3)", float, 1, 5,
            "Trabajar, diario, chat y voz. Va aparte del tope de bonificaciones."),
    Setting("booster", "booster.gacha_luck", "Gacha: prob. extra (0.2 = +20%)", float, 0, 2,
            "Sube la prob. de legendaria y épica. El pity no cambia."),
    Setting("booster", "booster.reward", "Créditos al boostear", int, 0, 10_000_000),
]

SETTINGS_BY_PATH = {S.path: S for S in SETTINGS}

WORK_LINES = [
    "Repartiste pizzas bajo la lluvia",
    "Le arreglaste el WiFi a tu abuela",
    "Paseaste a 7 perros a la vez",
    "Vendiste stickers en la puerta del colegio",
    "Hiciste de extra en una telenovela",
    "Moderaste un chat lleno de bots",
    "Lavaste platos en un restaurante de dudosa reputación",
    "Fuiste DJ en un cumpleaños infantil",
    "Le hiciste la tarea al primo",
    "Cuidaste el puesto de empanadas",
]
