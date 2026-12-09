"""
Casino on the website: the same games, rules, limits, cooldowns and house edge as /casino in Discord.
Every bet goes through core/economy (Casino.Start / Pay), so balances, ledger and stats stay as one.

Instant games (the result is decided in one request): slots (as "deluxe"), coinflip, roulette, race.
Games that take several clicks (crash, blackjack, mines, higher/lower) live in core.web.live.
"""

import asyncio
import logging
import time
from datetime import datetime, timezone

from core.economy.casino import (
    SLOT_SYMBOLS,
    THREE_PAYS,
    TWO_PAYS,
    HORSES,
    CoinflipPayout,
    EffectiveEdge,
    GameSettings,
    RouletteBet,
    RaceFrames,
    RaceMultiplier,
    RaceWinner,
    RouletteMultiplier,
    SlotScale,
    SlotsPayout,
    SpinReels,
    Winnings,
    RED,
)
from core.economy.constants import GAMES, MODULE
from core.economy.service import EconomyError, InsufficientFunds
from core.web import live as L

logger = logging.getLogger(__name__)

ROUNDS = "web_casino_rounds"  # what was played on the website, for "Partidas recientes"
SYMBOL_IDS = {"🍒": "cherry", "🍋": "lemon", "🍇": "grape", "🔔": "bell", "⭐": "star", "💎": "diamond", "7️⃣": "seven"}
# What the website offers and under which bot game each one counts (limits, edge, cooldown, stats).
INSTANT = {"slots": "deluxe", "coinflip": "coinflip", "roulette": "roulette", "race": "race"}
LIVE = ["crash", "blackjack", "mines", "hilo"]  # the bot game has the same name
WAIT_MAX, WAIT_STEP = 20.0, 0.1  # crash "wait": the longest a request is held, and how often it looks
WEB_GAMES = INSTANT | {G: G for G in LIVE}
SOON: list[str] = []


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
        self.live: dict[tuple[int, int, str], L.Live] = {}  # games in progress
        self.last: dict[tuple[int, int, str], L.Live] = {}  # each member's last finished game, to show how it ended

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
            if "max_multiplier" in S:
                Games[Web]["max_multiplier"] = S["max_multiplier"]
        Games["slots"]["paytable"] = Paytable(Games["slots"]["edge"])
        Games["roulette"]["red"] = sorted(RED)
        Games["race"]["horses"] = [
            {"name": N, "chance": C, "multiplier": round(RaceMultiplier(i, Games["race"]["edge"]), 2)} for i, (N, C) in enumerate(HORSES)
        ]
        Games["mines"]["tiles"] = L.MINES_TILES
        Account = await self.eco.economy.Account(member.guild.id, member.id)
        Stats = Account.get("casino", {})
        return {
            "enabled": await self.Enabled(bot_config),
            "balance": int(Account.get("balance", 0)),
            "currency": Config["currency"],
            "luck": Luck,
            "games": Games,
            "soon": [{"id": G, "name": GAMES[G].split(" ", 1)[1]} for G in SOON],
            "live": [G for (Gid, Uid, G) in self.live if Gid == member.guild.id and Uid == member.id],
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
        if game in LIVE:
            Action = str(body.get("action") or "start")
            if Action != "start":
                return await self.Act(member, game, Action, body)
            return await self.Begin(member, game, body)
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
        if game == "race":
            try:
                Horse = int(body.get("horse"))
            except (TypeError, ValueError):
                Horse = -1
            if not 0 <= Horse < len(HORSES):
                raise WebCasinoError("Elige un caballo.")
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
        elif game == "race":
            Winner = RaceWinner(Casino.rng)
            Multiplier = RaceMultiplier(Horse, Edge)
            Payout = Winnings(Bet, Multiplier) if Winner == Horse else 0
            Result = {"horse": Horse, "winner": Winner, "multiplier": round(Multiplier, 4), "frames": RaceFrames(Winner, Casino.rng, frames=6)}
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

    # ---------------- games that take several clicks ----------------

    def Key(self, member, game: str) -> tuple[int, int, str]:
        return (member.guild.id, member.id, game)

    async def State(self, member, game: str) -> dict:
        """The game in progress (or the last one, finished), to pick it up after reloading the page."""
        if game not in LIVE:
            raise WebCasinoError("Ese juego no existe.", 404)
        Key = self.Key(member, game)
        Live = self.live.get(Key)
        if Live:
            return await self.Show(Live)
        return {"game": game, "active": False}

    async def Begin(self, member, game: str, body: dict) -> dict:
        Raw = Amount(body.get("amount"))
        try:
            L.Options(game, body)
        except L.LiveError as e:
            raise WebCasinoError(str(e))
        Config = await self.eco_config()
        Casino = self.eco.casino
        try:
            Bet, Edge, _ = await Casino.Start(member, game, Raw, Config, exclusive=True)
        except InsufficientFunds as e:
            raise WebCasinoError(f"No te alcanza: tienes {e.balance:,}.".replace(",", "."))
        except EconomyError as e:
            raise WebCasinoError(str(e))
        try:
            State = L.NewState(game, Bet, Edge, Config, Casino.rng, body)
        except Exception:
            # Should never happen (options were checked), but don't keep the bet if it does.
            await Casino.Pay(member, game, Bet)
            Casino.Finish(member, game)
            raise
        Live = L.Live(game, member, State, Edge)
        self.live[self.Key(member, game)] = Live
        async with Live.lock:
            if State.finished:  # a blackjack dealt as 21
                await self.Settle(Live)
            else:
                self.Arm(Live)
            return await self.Show(Live)

    async def Act(self, member, game: str, action: str, body: dict) -> dict:
        Key = self.Key(member, game)
        Live = self.live.get(Key)
        if game == "crash" and action == "wait":
            # One request per rocket instead of one every half second: it comes back when the round ends
            # (explosion, auto cash-out or a cash-out from another request), or after WAIT_MAX, to be asked again.
            if Live:
                await self.WaitCrash(Live)
            action = "status"
        if not Live:
            Last = self.last.get(Key)
            if Last and action in ("status", "cashout", "stand"):
                return await self.Show(Last)
            raise WebCasinoError("No tienes ninguna partida en curso.", 409)
        async with Live.lock:
            if not Live.settled:
                S = Live.state
                try:
                    if action == "double":
                        await self.Double(Live)
                    else:
                        L.Apply(Live, action, body)
                except L.LiveError as e:
                    raise WebCasinoError(str(e))
                if S.finished:
                    await self.Settle(Live)
                elif game != "crash":
                    self.Arm(Live)  # the idle clock starts again after every move
            return await self.Show(Live)

    async def WaitCrash(self, live: L.Live):
        """Sleeps until the rocket's round is over (or WAIT_MAX seconds), without holding its lock."""
        Until = time.monotonic() + WAIT_MAX
        while not live.settled and not live.state.finished:
            Left = min(Until - time.monotonic(), live.state.Ends() - live.state.Elapsed())
            if Left <= 0:
                return  # it's over (the status that follows says how) or it's time to answer and be asked again
            await asyncio.sleep(min(WAIT_STEP, Left))

    async def Double(self, live: L.Live):
        S = live.state
        if not L.BlackjackView(S)["can_double"]:
            raise L.LiveError("Solo puedes doblar con tus dos primeras cartas.")
        try:
            await self.eco.casino.Raise(live.member, "blackjack", S.bet)
        except InsufficientFunds as e:
            raise L.LiveError(f"Para doblar necesitas {S.bet:,} y tienes {e.balance:,}.".replace(",", "."))
        S.Double()

    async def Show(self, live: L.Live) -> dict:
        Balance = live.balance
        if Balance is None:
            Balance = await self.eco.economy.PeekBalance(live.member.guild.id, live.member.id)
        return {"active": not live.settled, "balance": Balance, **live.View()}

    def Arm(self, live: L.Live):
        """(Re)starts the clock that ends the game if the player walks away."""
        if live.timer and not live.timer.done():
            live.timer.cancel()
        live.timer = asyncio.create_task(self.Expire(live, L.Delay(live)))

    async def Expire(self, live: L.Live, delay: float):
        try:
            await asyncio.sleep(delay)
            async with live.lock:
                if live.settled:
                    return
                L.Abandon(live)
                await self.Settle(live, from_timer=True)
        except asyncio.CancelledError:
            pass
        except Exception:
            logger.exception("[Web] Could not end an abandoned %s game", live.game)

    async def Settle(self, live: L.Live, from_timer: bool = False):
        """Pays once, frees the member to play again and records the round."""
        if live.settled:
            return
        live.settled = True
        if live.timer and not from_timer and not live.timer.done():
            live.timer.cancel()
        Member, Casino, S = live.member, self.eco.casino, live.state
        Key = self.Key(Member, live.game)
        try:
            live.balance = await Casino.Pay(Member, live.game, S.payout)
        finally:
            Casino.Finish(Member, live.game)
            if self.live.get(Key) is live:
                del self.live[Key]
            self.last[Key] = live
        await self.db[ROUNDS].insert_one({"guild_id": Member.guild.id, "user_id": Member.id, "game": live.game,
                                          "bet": S.bet, "payout": S.payout, "ts": Now()})
        if self.played:
            self.played(Member.id)

    async def Close(self):
        """Bot shutting down: end every game in progress so nobody loses a bet in the middle of it."""
        for Live in list(self.live.values()):
            async with Live.lock:
                if not Live.settled:
                    if Live.game == "crash":
                        Live.state.CashOut()  # cash out where the rocket is (or explode, if it already did)
                    else:
                        L.Abandon(Live)
                    await self.Settle(Live)
