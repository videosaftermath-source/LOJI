"""
Casino on the website: the same games, rules, limits, cooldowns and house edge as /casino in Discord.
Every bet goes through core/economy (Casino.Start / Pay), so balances, ledger and stats stay as one.

Instant games here (the result is decided in one request): slots (as "deluxe"), coinflip, roulette.
"""

from datetime import datetime, timezone

from core.economy.casino import (
    SLOT_SYMBOLS,
    THREE_PAYS,
    TWO_PAYS,
    CoinflipPayout,
    EffectiveEdge,
    GameSettings,
    RouletteBet,
    RouletteMultiplier,
    SlotScale,
    SlotsPayout,
    SpinReels,
    Winnings,
    RED,
)
from core.economy.constants import GAMES, MODULE
from core.economy.service import EconomyError, InsufficientFunds

ROUNDS = "web_casino_rounds"  # what was played on the website, for "Partidas recientes"
SYMBOL_IDS = {"🍒": "cherry", "🍋": "lemon", "🍇": "grape", "🔔": "bell", "⭐": "star", "💎": "diamond", "7️⃣": "seven"}
# What the website offers and under which bot game each one counts (limits, edge, cooldown, stats).
WEB_GAMES = {"slots": "deluxe", "coinflip": "coinflip", "roulette": "roulette"}
SOON = ["crash", "blackjack", "mines", "hilo", "race"]


class WebCasinoError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def Now() -> datetime:
    return datetime.now(timezone.utc)


def Amount(raw) -> str:
    """The bet as the bot's parser expects it (it understands 500, 1.5k, todo, mitad)."""
    Text = str(raw if raw is not None else "").strip()
    if not Text or len(Text) > 20:
        raise WebCasinoError("Pon una cantidad válida.")
    return Text


def Paytable(edge: float) -> list[dict]:
    Scale = SlotScale(edge)
    return [
        {
            "symbol": SYMBOL_IDS[S],
            "three": round(THREE_PAYS[S] * Scale, 2),
            "two": round(TWO_PAYS[S] * Scale, 2) if S in TWO_PAYS else None,
        }
        for S, _ in reversed(SLOT_SYMBOLS)
    ]


class WebCasino:
    def __init__(self, db, eco, eco_config, played=None):
        """eco: core.economy.registry.Services; eco_config: async () -> the guild's economy config."""
        self.db = db
        self.eco = eco
        self.eco_config = eco_config
        self.played = played  # (user_id) -> None: counts for quests, like playing in Discord

    async def Setup(self):
        await self.db[ROUNDS].create_index([("guild_id", 1), ("ts", -1)])
        await self.db[ROUNDS].create_index("ts", expireAfterSeconds=30 * 86400)

    async def Enabled(self, config: dict | None) -> bool:
        return bool(((config or {}).get("Modules") or {}).get(MODULE))

    async def Lobby(self, member, bot_config: dict | None) -> dict:
        Config = await self.eco_config()
        Luck = await self.eco.casino.Luck(member.guild.id, member.id, Config)
        Games = {}
        for Web, Bot in WEB_GAMES.items():
            S = GameSettings(Config, Bot)
            Games[Web] = {
                "name": GAMES[Bot].split(" ", 1)[1] if Web != "slots" else "Tragamonedas",
                "min": S["min"], "max": S["max"], "cooldown": S["cooldown"],
                "edge": round(EffectiveEdge(S["edge"], Luck), 4),
            }
        Games["slots"]["paytable"] = Paytable(Games["slots"]["edge"])
        Games["roulette"]["red"] = sorted(RED)
        Account = await self.eco.economy.Account(member.guild.id, member.id)
        Stats = Account.get("casino", {})
        return {
            "enabled": await self.Enabled(bot_config),
            "balance": int(Account.get("balance", 0)),
            "currency": Config["currency"],
            "luck": Luck,
            "games": Games,
            "soon": [{"id": G, "name": GAMES[G].split(" ", 1)[1]} for G in SOON],
            "stats": {K: int(Stats.get(K, 0)) for K in ("games", "wagered", "won")},
            "recent": await self.Recent(member.guild),
        }

    async def Recent(self, guild, limit: int = 12) -> list[dict]:
        Docs = await self.db[ROUNDS].find({"guild_id": guild.id}).sort("ts", -1).limit(limit).to_list(length=limit)
        Out = []
        for D in Docs:
            M = guild.get_member(D["user_id"])
            Out.append({
                "user": M.display_name if M else "Alguien",
                "avatar": str(M.display_avatar.replace(size=64).url) if M else None,
                "game": D["game"], "bet": D["bet"], "payout": D["payout"],
                "ts": D["ts"].replace(tzinfo=timezone.utc).isoformat() if D["ts"].tzinfo is None else D["ts"].isoformat(),
            })
        return Out

    async def Play(self, member, bot_config: dict | None, game: str, body: dict) -> dict:
        if game not in WEB_GAMES:
            raise WebCasinoError("Ese juego no existe.", 404)
        if not await self.Enabled(bot_config):
            raise WebCasinoError("La economía está desactivada en el servidor.", 403)
        Raw = Amount(body.get("amount"))
        # Validate the choice before taking any money.
        if game == "coinflip":
            Side = str(body.get("side", "")).lower()
            if Side not in ("cara", "cruz"):
                raise WebCasinoError("Elige cara o cruz.")
        if game == "roulette":
            try:
                Label, Winning = RouletteBet(str(body.get("bet", "")))
            except EconomyError as e:
                raise WebCasinoError(str(e))
        Config = await self.eco_config()
        Casino = self.eco.casino
        try:
            Bet, Edge, Luck = await Casino.Start(member, WEB_GAMES[game], Raw, Config)
        except InsufficientFunds as e:
            raise WebCasinoError(f"No te alcanza: tienes {e.balance:,}.".replace(",", "."))
        except EconomyError as e:
            raise WebCasinoError(str(e))
        if game == "slots":
            Reels = SpinReels(Casino.rng)
            Payout = SlotsPayout(Bet, Reels, Edge)
            Result = {"reels": [SYMBOL_IDS[R] for R in Reels]}
        elif game == "coinflip":
            Landed = Casino.rng.choice(["cara", "cruz"])
            Payout = CoinflipPayout(Bet, Landed == Side, Edge)
            Result = {"side": Side, "landed": Landed}
        else:
            Number = Casino.rng.randrange(37)
            Multiplier = RouletteMultiplier(Winning, Edge)
            Payout = Winnings(Bet, Multiplier) if Number in Winning else 0
            Result = {"choice": Label, "number": Number, "color": "green" if Number == 0 else ("red" if Number in RED else "black"),
                      "multiplier": round(Multiplier, 4)}
        Balance = await Casino.Pay(member, WEB_GAMES[game], Payout)
        await self.db[ROUNDS].insert_one({"guild_id": member.guild.id, "user_id": member.id, "game": game,
                                          "bet": Bet, "payout": Payout, "ts": Now()})
        if self.played:
            self.played(member.id)
        return {"game": game, "bet": Bet, "payout": Payout, "balance": Balance, "edge": round(Edge, 4), **Result}
