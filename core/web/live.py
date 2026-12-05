"""
Casino games on the website that take several clicks: crash, blackjack, mines and higher/lower.

The rules are the bot's own (core.economy.casino). A game lives in memory, inside the bot, while
it's being played, like the Discord version. It's exclusive with the same game in Discord (one at
a time per member), and if the player walks away it ends on its own after a while, just as it does
in Discord: blackjack stands, mines and higher/lower cash out, crash pays the auto cash-out or explodes.
"""

import asyncio
import math
import time
from dataclasses import dataclass, field

from core.economy.casino import (
    CRASH_GROWTH,
    MINES_TILES,
    RANKS,
    Blackjack,
    CrashMultiplier,
    CrashPoint,
    CrashSeconds,
    HandValue,
    HiLoChance,
    HiLoGame,
    MinesGame,
    Winnings,
)

IDLE = {"blackjack": 120, "mines": 180, "hilo": 180}  # seconds before an abandoned game ends itself
CRASH_GRACE = 0.25  # the end-of-round clock fires a moment late so it never beats a status check


def Card(card) -> dict:
    Rank, Suit = card
    return {"rank": Rank, "suit": Suit, "red": Suit in "♥♦"}


def HiLoCard(card) -> dict:
    return Card((RANKS[card[0] - 1], card[1])) | {"value": card[0]}


@dataclass
class CrashRound:
    """The rocket. `crash` is decided at the start and never leaves the bot until it explodes."""

    bet: int
    edge: float
    crash: float
    auto: float | None
    start: float = field(default_factory=time.monotonic)
    cashed: float | None = None
    finished: bool = False
    payout: int = 0

    def Elapsed(self) -> float:
        return time.monotonic() - self.start

    def Now(self) -> float:
        return CrashMultiplier(self.Elapsed())

    def Ends(self) -> float:
        """Seconds from the start until the round ends by itself (auto cash-out or explosion)."""
        Target = self.crash if not self.auto or self.auto >= self.crash else self.auto
        return CrashSeconds(Target)

    def CashOut(self) -> bool:
        if self.finished:
            return False
        Now = self.Now()
        if Now >= self.crash:
            return self.Expire()
        if self.auto and Now >= self.auto:
            Now = self.auto
        self.cashed, self.finished = Now, True
        self.payout = Winnings(self.bet, Now)
        return True

    def Expire(self) -> bool:
        """The clock reached the end: auto cash-out if it came first, otherwise it exploded."""
        if self.finished:
            return False
        self.finished = True
        if self.auto and self.auto < self.crash:
            self.cashed, self.payout = self.auto, Winnings(self.bet, self.auto)
        return True

    def Due(self) -> bool:
        return not self.finished and self.Elapsed() >= self.Ends()

    def View(self) -> dict:
        Out = {"bet": self.bet, "growth": CRASH_GROWTH, "auto": self.auto, "elapsed": round(self.Elapsed(), 3), "finished": self.finished}
        if self.finished:
            Out |= {"crash": self.crash, "cashed": self.cashed, "payout": self.payout}
        return Out


def BlackjackView(game: Blackjack) -> dict:
    Dealer = game.dealer if game.finished else game.dealer[:1]
    return {
        "bet": game.bet,
        "player": [Card(C) for C in game.player],
        "dealer": [Card(C) for C in Dealer] + ([] if game.finished else [None]),
        "player_total": HandValue(game.player)[0],
        "dealer_total": HandValue(Dealer)[0],
        "soft": HandValue(game.player)[1],
        "can_double": not game.finished and len(game.player) == 2 and not game.doubled,
        "doubled": game.doubled,
        "finished": game.finished,
        "result": game.result,
        "payout": game.payout,
    }


def MinesView(game: MinesGame) -> dict:
    Left = game.tiles - game.mines - len(game.revealed)
    Out = {
        "bet": game.bet,
        "mines": game.mines,
        "tiles": game.tiles,
        "revealed": sorted(game.revealed),
        "multiplier": round(game.Multiplier(), 4),
        "next": round(game.Multiplier(len(game.revealed) + 1), 4) if Left > 0 else None,
        "chance": round(Left / (game.tiles - len(game.revealed)), 4) if Left > 0 else 0,
        "cap": game.cap,
        "finished": game.finished,
        "payout": game.payout,
    }
    if game.finished:
        Out |= {"bombs": sorted(game.bombs), "exploded": game.exploded}
    return Out


def HiLoView(game: HiLoGame) -> dict:
    Value = game.card[0]
    return {
        "bet": game.bet,
        "card": HiLoCard(game.card),
        "previous": HiLoCard(game.previous) if game.previous else None,
        "streak": game.streak,
        "multiplier": round(game.Multiplier(), 4),
        "higher": {"chance": round(HiLoChance(Value, True), 4), "multiplier": round(game.Next(True), 4)},
        "lower": {"chance": round(HiLoChance(Value, False), 4), "multiplier": round(game.Next(False), 4)},
        "cap": game.cap,
        "finished": game.finished,
        "lost": game.lost,
        "payout": game.payout,
    }


VIEWS = {"crash": lambda g: g.View(), "blackjack": BlackjackView, "mines": MinesView, "hilo": HiLoView}


class LiveError(Exception):
    pass


@dataclass
class Live:
    """One game being played: the rules object plus what's needed to pay it once."""

    game: str
    member: object
    state: object
    edge: float
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    timer: asyncio.Task | None = None
    settled: bool = False
    balance: int | None = None

    def View(self) -> dict:
        return {"game": self.game, "edge": round(self.edge, 4), **VIEWS[self.game](self.state)}


def NewState(game: str, bet: int, edge: float, config: dict, rng, body: dict):
    """The rules object for a new game. Raises LiveError for bad options (checked before charging)."""
    Settings = config["casino"][game]
    if game == "crash":
        Auto = Options(game, body)["auto"]
        return CrashRound(bet, edge, CrashPoint(edge, Settings["max_multiplier"], rng), Auto)
    if game == "blackjack":
        State = Blackjack(bet, edge, rng)
        State.Deal()
        return State
    if game == "mines":
        return MinesGame(bet, Options(game, body)["mines"], edge, rng, cap=Settings["max_multiplier"])
    if game == "hilo":
        return HiLoGame(bet, edge, rng, cap=Settings["max_multiplier"])
    raise LiveError("Ese juego no existe.")


def Options(game: str, body: dict) -> dict:
    """Validates a game's options from the request."""
    if game == "crash":
        Raw = body.get("auto")
        if Raw in (None, "", 0):
            return {"auto": None}
        try:
            Auto = math.floor(float(Raw) * 100) / 100
        except (TypeError, ValueError):
            raise LiveError("El retiro automático tiene que ser un número, por ejemplo 2.5.")
        if not 1.01 <= Auto <= 1000:
            raise LiveError("El retiro automático va de 1.01x a 1000x.")
        return {"auto": Auto}
    if game == "mines":
        try:
            Mines = int(body.get("mines", 3))
        except (TypeError, ValueError):
            raise LiveError("Pon cuántas minas quieres.")
        if not 1 <= Mines < MINES_TILES:
            raise LiveError(f"Pon entre 1 y {MINES_TILES - 1} minas.")
        return {"mines": Mines}
    return {}


ACTIONS = {
    "crash": {"cashout", "status"},
    "blackjack": {"hit", "stand", "double"},
    "mines": {"reveal", "cashout"},
    "hilo": {"higher", "lower", "cashout"},
}


def Apply(live: Live, action: str, body: dict) -> None:
    """Runs a move that needs no money (blackjack double is handled by the caller)."""
    S = live.state
    if action not in ACTIONS[live.game]:
        raise LiveError("Esa jugada no existe en este juego.")
    if S.finished:
        return
    if live.game == "crash":
        if action == "cashout":
            S.CashOut()
        elif S.Due():
            S.Expire()
    elif live.game == "blackjack":
        S.Hit() if action == "hit" else S.Stand()
    elif live.game == "mines":
        if action == "cashout":
            S.CashOut()
        else:
            try:
                Tile = int(body.get("tile"))
            except (TypeError, ValueError):
                raise LiveError("Elige una casilla.")
            if not 0 <= Tile < S.tiles:
                raise LiveError("Esa casilla no existe.")
            S.Reveal(Tile)
    elif live.game == "hilo":
        if action == "cashout":
            S.CashOut()
        else:
            Higher = action == "higher"
            if not HiLoChance(S.card[0], Higher):
                raise LiveError("Con esa carta no se puede: elige la otra opción.")
            S.Guess(Higher)


def Abandon(live: Live) -> None:
    """What happens when the player leaves a game unfinished."""
    S = live.state
    if S.finished:
        return
    if live.game == "crash":
        S.Expire()
    elif live.game == "blackjack":
        S.Stand()
    else:
        S.CashOut()


def Delay(live: Live) -> float:
    if live.game == "crash":
        return max(0.0, live.state.Ends() - live.state.Elapsed()) + CRASH_GRACE
    return IDLE[live.game]
