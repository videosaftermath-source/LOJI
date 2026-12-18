"""
Drops: a prize dropped in the chat, won by whoever is fastest (made from the website's Entretenimiento tab).

  1. Optional announcement (the team's template or LOJI's design): what, where and when.
  2. At the set time LOJI gives the signal in the channel, and depending on the mode:
     - "palabra": the first ones to write the keyword win. One try each: your first message after the signal is
       your try (edited messages don't count, they aren't new messages).
     - "boton":   the first ones to press "¡Mío!" win.
     - "sorteo":  everyone presses "Participar" for a few minutes, then LOJI draws at random.
  3. Coins and a role are given by LOJI; anything else is claimed by ticket (it's in the prize text).

Pure logic here (no Discord), so it can be tested; the bot side is cogs/Modules/Growth/drops.py.
"""

import random
import re
import unicodedata
from datetime import datetime, timedelta, timezone

DROPS = "drops"
MODES = {"palabra": "Palabra clave", "boton": "El primero en pulsar", "sorteo": "Sorteo rápido"}
MAX_WINNERS = 20
KEYWORD_MAX = 40
PRIZE_MAX = 150
WINDOW = (1, 60)  # minutes: how long the drop stays open (the draw's time in "sorteo")
DEFAULT_WINDOW = {"palabra": 10, "boton": 10, "sorteo": 3}
LATEST = timedelta(days=30)  # the furthest a drop can be scheduled
COLOR = 0xBBA896


def Now() -> datetime:
    return datetime.now(timezone.utc)


def Aware(dt):
    return dt.replace(tzinfo=timezone.utc) if dt is not None and dt.tzinfo is None else dt


def Fold(text: str) -> str:
    """For comparing keywords: no accents, no case, single spaces, no punctuation at the ends."""
    Text = unicodedata.normalize("NFKD", str(text or ""))
    Text = "".join(C for C in Text if not unicodedata.combining(C)).casefold()
    return re.sub(r"\s+", " ", Text).strip(" .,;:!¡?¿\"'*_~`")


def CleanKeyword(text: str) -> str:
    Text = re.sub(r"\s+", " ", str(text or "")).strip()
    if not Text or not Fold(Text):
        raise ValueError("Pon la palabra clave que hay que escribir.")
    if len(Text) > KEYWORD_MAX:
        raise ValueError(f"La palabra clave puede tener hasta {KEYWORD_MAX} caracteres.")
    if re.search(r"<[@#:&]|https?://", Text):
        raise ValueError("La palabra clave no puede llevar menciones ni enlaces.")
    return Text


def Matches(content: str, keyword: str) -> bool:
    return bool(keyword) and Fold(content) == Fold(keyword)


def Ends(drop: dict) -> datetime:
    """When the drop closes (it opens at drop["at"])."""
    return Aware(drop.get("started_at") or drop["at"]) + timedelta(minutes=int(drop.get("window") or DEFAULT_WINDOW[drop["mode"]]))


def Due(drop: dict, now: datetime) -> str | None:
    """What the loop should do now: "start", "close" or nothing."""
    if drop.get("status") == "scheduled" and Aware(drop["at"]) <= now:
        return "start"
    if drop.get("status") == "live" and Ends(drop) <= now:
        return "close"
    return None


def Full(drop: dict) -> bool:
    return drop.get("mode") != "sorteo" and len(drop.get("winners") or []) >= int(drop["winners_count"])


def Pick(entries: list[int], count: int, rng: random.Random | None = None) -> list[int]:
    People = list(dict.fromkeys(entries))
    (rng or random.SystemRandom()).shuffle(People)
    return People[:count]


def AutoText(drop: dict) -> str:
    Parts = []
    if int(drop.get("coins") or 0):
        Parts.append(f"{int(drop['coins']):,} monedas".replace(",", "."))
    if drop.get("role"):
        Parts.append(f"<@&{drop['role']}>")
    return " y ".join(Parts)


def HowToWin(drop: dict) -> str:
    from core.fun_templates import Lines

    N = int(drop["winners_count"])
    Who = "el primero" if N == 1 else f"los {N} primeros"
    if drop["mode"] == "palabra":
        return Lines(["**Quédate en el chat** y atento a la señal.",
                      f"**Sé {Who}** en escribir **{drop['keyword']}** cuando LOJI lo indique.",
                      "**Un solo intento:** cuenta tu primer mensaje después de la señal; los editados no cuentan."])
    if drop["mode"] == "boton":
        return Lines(["**Quédate en el chat** y atento a la señal.",
                      f"**Sé {Who}** en pulsar **¡Mío!** cuando salga el drop.",
                      "**Un clic por persona:** el botón se cierra en cuanto hay ganador."])
    return Lines(["**Quédate en el chat** y atento a la señal.",
                  f"Cuando salga, pulsa **Participar**: tienes **{int(drop.get('window') or 3)} min**.",
                  f"Al acabar, LOJI elige {'un ganador' if N == 1 else f'{N} ganadores'} al azar entre quienes participaron."])


def Values(drop: dict) -> dict:
    At = int(Aware(drop["at"]).timestamp())
    Fast = drop["mode"] != "sorteo"
    Winners = drop.get("winners") or []
    return {
        "premio": drop["prize"],
        "canal": f"<#{drop['channel_id']}>" if drop.get("channel_id") else "el chat",
        "unix": str(At),
        "cuando": f"<t:{At}:R>",
        "palabra": drop.get("keyword") or "",
        "ganadores": str(drop["winners_count"]),
        "ganadores_lista": " ".join(f"<@{U}>" for U in Winners) or "nadie",
        "anfitrion": f"<@{drop['host']}>",
        "banner": drop.get("banner") or "",
        "modo": MODES[drop["mode"]],
        "lema": "Sin aviso previo · El más rápido gana" if Fast else "Un drop con sorteo · El azar decide",
        "intro": ("No hay sorteo ni suerte: gana quien esté atento y reaccione primero." if Fast
                  else "Esta vez no gana el más rápido: entre todos los que participen, el azar decide."),
        "como_ganar": HowToWin(drop),
        "premios_auto": AutoText(drop),
        "id": drop["_id"],
    }


def DefaultDesign(drop: dict) -> list[dict]:
    """LOJI's announcement, for when the team doesn't use its own JSON."""
    Items = []
    if drop.get("banner"):
        Items.append({"type": 12, "items": [{"media": {"url": "{banner}"}}]})
    Items += [
        {"type": 10, "content": "## 🎁 ¡Drop en el chat!\n-# {lema}\n\nVamos a soltar **{premio}** en {canal} {cuando}."},
        {"type": 14, "divider": True, "spacing": 1},
        {"type": 10, "content": "### Cómo ganar\n{como_ganar}"},
        {"type": 10, "content": "-# Organiza {anfitrion}"},
    ]
    return [{"type": 17, "accent_color": COLOR, "components": Items}]


def Signal(drop: dict, entries: int = 0) -> list[dict]:
    """The message at the moment of the drop (and how it looks once it's over)."""
    Id, Mode, Status = drop["_id"], drop["mode"], drop.get("status")
    Winners = drop.get("winners") or []
    Prize = drop["prize"]
    if Status in ("ended", "cancelled"):
        if Status == "cancelled":
            Text = f"## ~~🎁 {Prize}~~\nEste drop se canceló."
        elif Winners:
            Text = f"## 🎁 {Prize}\n**{'Ganador' if len(Winners) == 1 else 'Ganadores'}:** " + " ".join(f"<@{U}>" for U in Winners)
        else:
            Text = f"## 🎁 {Prize}\nNadie se lo llevó esta vez."
        Rows = []
    else:
        Close = int(Ends(drop).timestamp())
        if Mode == "palabra":
            Text = f"## 🎁 ¡DROP! {Prize}\n# Escribe **{drop['keyword']}**\n-# Un intento por persona · se cierra <t:{Close}:R>"
            Rows = []
        elif Mode == "boton":
            Text = f"## 🎁 ¡DROP! {Prize}\nPulsa **¡Mío!** antes que nadie.\n-# Se cierra <t:{Close}:R>"
            Rows = [{"type": 1, "components": [{"type": 2, "style": 3, "custom_id": f"drop:{Id}:claim", "label": "¡Mío!", "emoji": {"name": "🎁"}}]}]
        else:
            Text = f"## 🎁 ¡DROP! {Prize}\nPulsa **Participar**: el sorteo es <t:{Close}:R>."
            Rows = [{"type": 1, "components": [{"type": 2, "style": 3, "custom_id": f"drop:{Id}:join", "label": f"Participar · {entries}", "emoji": {"name": "🎟️"}}]}]
    Items = [{"type": 10, "content": Text}]
    Auto = AutoText(drop)
    if Auto and Status not in ("cancelled",):
        Items.append({"type": 10, "content": f"-# Se entrega solo: {Auto}"})
    return [{"type": 17, "accent_color": COLOR, "components": Items + Rows}]


def Check(draft: dict, now: datetime) -> dict:
    """The website's form -> a clean drop (without ids or messages). Raises ValueError with the reason."""
    Mode = draft.get("mode")
    if Mode not in MODES:
        raise ValueError("Elige cómo se gana el drop.")
    Prize = re.sub(r"\s+", " ", str(draft.get("prize") or "")).strip()
    if not Prize:
        raise ValueError("Pon el premio.")
    if len(Prize) > PRIZE_MAX:
        raise ValueError(f"El premio puede tener hasta {PRIZE_MAX} caracteres.")
    try:
        Given = lambda K, Default: Default if draft.get(K) in (None, "") else draft.get(K)  # noqa: E731
        Winners = int(Given("winners", 1))
        Coins = int(str(Given("coins", 0)).replace(".", ""))
        Window = int(Given("window", DEFAULT_WINDOW[Mode]))
    except (TypeError, ValueError):
        raise ValueError("Ganadores, monedas y minutos tienen que ser números.")
    if not 1 <= Winners <= MAX_WINNERS:
        raise ValueError(f"Ganadores de 1 a {MAX_WINNERS}.")
    if not 0 <= Coins <= 10_000_000:
        raise ValueError("Las monedas van de 0 a 10.000.000.")
    if not WINDOW[0] <= Window <= WINDOW[1]:
        raise ValueError(f"Los minutos van de {WINDOW[0]} a {WINDOW[1]}.")
    At = draft.get("at") or now
    if At < now - timedelta(minutes=1):
        raise ValueError("La hora del drop ya pasó.")
    if At > now + LATEST:
        raise ValueError("Como mucho, un drop se programa a 30 días.")
    Banner = str(draft.get("banner") or "").strip()
    if Banner and not re.match(r"^https://\S+$", Banner):
        raise ValueError("El banner tiene que ser un enlace https://.")
    return {
        "prize": Prize, "mode": Mode, "keyword": CleanKeyword(draft.get("keyword")) if Mode == "palabra" else None,
        "winners_count": Winners, "coins": Coins, "window": Window, "at": max(At, now), "banner": Banner,
    }


def Announcement(drop: dict) -> list[dict]:
    """The announcement's components: the team's JSON or LOJI's design, with the variables filled. Raises ValueError."""
    from core.community import FillJson, ParseCardJson
    from core.fun_templates import DropMedia
    from core.ticket_v2 import PLACEHOLDER

    Design = ParseCardJson(drop["json"]) if drop.get("json") else DefaultDesign(drop)

    def NoButtons(items):  # an announcement has no buttons: the {botones} line goes away
        return [dict(I, components=NoButtons(I["components"])) if I.get("type") == 17 else I for I in items
                if not (I.get("type") == 10 and str(I.get("content", "")).strip() == PLACEHOLDER)]

    return NoButtons(DropMedia(FillJson(Design, Values(drop))))
