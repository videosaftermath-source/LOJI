"""
Giveaways (/sorteo): one message with a join button, optional entry fee in coins, roles that are required or
blocked, roles with better odds (x1.2 for boosters...), N winners drawn fairly by weight, reroll and cancel
(with refunds).

- The design is the default one, or the admin's own Components V2 JSON; LOJI adds the buttons (at "{botones}",
  or at the end of the last container) and fills the {variables}.
- Requirements and odds are checked again at the draw: whoever left the server or lost a required role is out.
- Pure logic here (no Discord), so it can be tested.
"""

import random
import re
from datetime import datetime, timedelta, timezone

GIVEAWAYS = "giveaways"
ENTRIES = "giveaway_entries"
MIN_TIME, MAX_TIME = timedelta(minutes=1), timedelta(days=60)
MAX_WINNERS = 20
MAX_BONUS = 10.0
MAX_ROLES = 5  # required / blocked / with bonus
MAX_CONDITIONS, CONDITION_MAX = 3, 120  # free-text requirements ("Seguir a @x en Instagram")
COUNT_EVERY = 15  # seconds between updates of the participant count on the message

SETTINGS = {
    "bonuses": [],  # the defaults for new giveaways: [{"role": id, "x": 1.2}]
    "color": "#BBA896",
    "banner": "",
}

# Said on the message (one at random per giveaway) and when the winners come out.
PHRASES = [
    "LOJI no hace trampa. LOJI no necesita hacer trampa.",
    "Participar es gratis. Perder también.",
    "Las probabilidades están de tu lado. O no. Es un sorteo.",
    "Si no ganas, la culpa es del algoritmo. El algoritmo soy yo.",
    "Pulsa el botón. Es lo más productivo que harás hoy.",
    "Una persona va a ganar. Las demás van a decir que estaba arreglado.",
    "Sin trampas, sin favoritos, sin devolución de ilusiones.",
    "Ganar no te hace mejor persona, pero ayuda.",
    "Elegido al azar por una IA que no te debe nada.",
    "Rezarle a LOJI no sube tus probabilidades. Pero no te prohíbo intentarlo.",
]
WIN_LINES = [
    "Felicidades {ganadores}: te llevas **{premio}**. Los demás, suerte en el próximo. O en la vida.",
    "{ganadores} se lleva **{premio}**. No, no estaba arreglado. Sí, lo dices porque perdiste.",
    "Y el universo (o sea, yo) eligió a {ganadores}. **{premio}** es tuyo.",
    "{ganadores}, ganaste **{premio}**. Los que no: el botón sigue ahí para el próximo sorteo.",
]
NOBODY = "Nadie participó en **{premio}**. Me lo quedo yo, gracias."
NOBODY_VALID = "Nadie que participó en **{premio}** cumplía los requisitos al final. Me lo quedo yo."


def Now() -> datetime:
    return datetime.now(timezone.utc)


def Aware(dt):
    return dt.replace(tzinfo=timezone.utc) if dt is not None and dt.tzinfo is None else dt


def ParseDuration(text: str) -> timedelta:
    """'1d 2h 30m', '90m', '2h', '45s', '1 semana' -> timedelta. Raises ValueError with a message for the admin."""
    Text = (text or "").lower().replace(",", " ").strip()
    Units = {"s": 1, "seg": 1, "m": 60, "min": 60, "h": 3600, "d": 86400, "dia": 86400, "día": 86400, "dias": 86400, "días": 86400,
             "sem": 604800, "semana": 604800, "semanas": 604800}
    Parts = re.findall(r"(\d+)\s*([a-zíá]+)", Text)
    if not Parts or re.sub(r"(\d+)\s*([a-zíá]+)", "", Text).strip():
        raise ValueError("No entiendo la duración. Usa por ejemplo `1d 2h`, `90m` o `3 días`.")
    Seconds = 0
    for Number, Unit in Parts:
        if Unit not in Units:
            raise ValueError(f"No conozco la unidad `{Unit}`. Usa s, m, h, d o semanas.")
        Seconds += int(Number) * Units[Unit]
    Total = timedelta(seconds=Seconds)
    if not MIN_TIME <= Total <= MAX_TIME:
        raise ValueError("La duración va de 1 minuto a 60 días.")
    return Total


def Eligible(role_ids: set[int], required: list[int], blocked: list[int], any_: bool = False) -> tuple[bool, str]:
    """(can join, why not). Required: all of them, or with `any_` one of them is enough. Blocked: none of them."""
    if any_ and required:
        if not any(R in role_ids for R in required):
            return False, "Necesitas uno de estos roles: " + RolesText(required, True) + "."
    else:
        Missing = [R for R in required if R not in role_ids]
        if Missing:
            return False, "Te falta " + ", ".join(f"<@&{R}>" for R in Missing) + "."
    Banned = [R for R in blocked if R in role_ids]
    if Banned:
        return False, "Con " + ", ".join(f"<@&{R}>" for R in Banned) + " no puedes participar."
    return True, ""


def RolesText(roles: list[int], any_: bool = False) -> str:
    """The required roles as one line: "@A, @B" (all of them) or "@A o @B" (one is enough)."""
    Names = [f"<@&{R}>" for R in roles]
    if any_ and len(Names) > 1:
        return ", ".join(Names[:-1]) + " o " + Names[-1]
    return ", ".join(Names)


def Required(gw: dict) -> str:
    """The required roles of a giveaway, with "uno de" when one is enough."""
    R = gw.get("required") or []
    return ("uno de " if gw.get("required_any") and len(R) > 1 else "") + RolesText(R, bool(gw.get("required_any")))


def AgeOk(created_at, joined_at, now: datetime, gw: dict) -> tuple[bool, str]:
    """Minimum account age and minimum time in the server (in days; 0 = no minimum)."""
    Account, Member = int(gw.get("min_account_days") or 0), int(gw.get("min_member_days") or 0)
    if Account and (not created_at or now - Aware(created_at) < timedelta(days=Account)):
        return False, f"Tu cuenta de Discord tiene que tener al menos **{Account}** días."
    if Member and (not joined_at or now - Aware(joined_at) < timedelta(days=Member)):
        return False, f"Tienes que llevar al menos **{Member}** días en el servidor."
    return True, ""


MANUAL_MAX = 150  # a prize the host hands over themselves ("Nitro Basic")
SECRETS_MAX = 50  # codes or links sent privately to the winners, one each (or the same one to all)
SECRET_MAX = 300


def ParseSecrets(value) -> list[str]:
    """Codes or links, one per line (or a list). ValueError with what's wrong."""
    Lines = value if isinstance(value, list) else str(value or "").splitlines()
    Out = [str(L).strip() for L in Lines if str(L).strip()]
    if len(Out) > SECRETS_MAX:
        raise ValueError(f"Como mucho {SECRETS_MAX} códigos o enlaces.")
    if any(len(L) > SECRET_MAX for L in Out):
        raise ValueError(f"Cada código o enlace puede tener hasta {SECRET_MAX} caracteres.")
    return Out


def NextSecret(secrets: list[str], given: dict, user_id: int) -> str | None:
    """The code for this winner: the same one if they already got it; one code = everybody gets it; else the next unused."""
    if not secrets:
        return None
    if str(user_id) in (given or {}):
        return None
    if len(secrets) == 1:
        return secrets[0]
    Used = set((given or {}).values())
    return next((S for S in secrets if S not in Used), None)


def AutoPrizeText(gw: dict) -> str:
    """The automatic prizes, in words ("" if none). Never the codes themselves."""
    Parts = []
    if int(gw.get("auto_coins") or 0):
        Parts.append(f"{Coins(gw['auto_coins'])} monedas")
    if gw.get("auto_role"):
        Days = int(gw.get("auto_role_days") or 0)
        Parts.append(f"<@&{gw['auto_role']}>" + (f" durante {Days} días" if Days else ""))
    if gw.get("auto_vip"):
        from core.vip import TIERS

        Parts.append(f"tier {TIERS[gw['auto_vip']]['name']} durante {int(gw.get('auto_vip_days') or 7)} días")
    if gw.get("secret_prizes"):
        Parts.append("un premio privado por MD")
    return " · ".join(Parts)


def ExpiredClaims(pending: dict, now: datetime) -> list[int]:
    """Winners who didn't claim in time. pending: str(user id) -> deadline."""
    return [int(U) for U, Until in (pending or {}).items() if now >= Aware(Until)]


def Weight(role_ids: set[int], bonuses: list[dict]) -> tuple[float, int | None]:
    """(odds multiplier, the role that gives it). The best bonus counts; they don't stack."""
    Best, Role = 1.0, None
    for B in bonuses or []:
        if B["role"] in role_ids and float(B["x"]) > Best:
            Best, Role = float(B["x"]), B["role"]
    return Best, Role


def Draw(entries: list[tuple[int, float]], winners: int, rng: random.Random | None = None) -> list[int]:
    """Weighted draw without repeats: each person's chance is their weight over what's left."""
    Rng = rng or random.SystemRandom()
    Pool = [(U, W) for U, W in entries if W > 0]
    Out = []
    while Pool and len(Out) < winners:
        Total = sum(W for _, W in Pool)
        Pick = Rng.random() * Total
        for I, (U, W) in enumerate(Pool):
            Pick -= W
            if Pick <= 0 or I == len(Pool) - 1:
                Out.append(U)
                Pool.pop(I)
                break
    return Out


def Chance(weight: float, total: float, winners: int) -> float:
    """Rough chance (0-1) of winning, to show people."""
    if total <= 0:
        return 0.0
    return min(1.0, weight / total * winners)


def ParseBonus(text: str) -> float:
    try:
        Value = float((text or "").strip().lower().lstrip("x").replace(",", "."))
    except ValueError:
        raise ValueError("El multiplicador es un número, por ejemplo `1.2` o `x2`.")
    if not 1.0 < Value <= MAX_BONUS:
        raise ValueError(f"El multiplicador va de más de 1 hasta {MAX_BONUS:g}.")
    return round(Value, 2)


def Coins(n: int) -> str:
    return f"{int(n):,}".replace(",", ".")


def Values(gw: dict, participants: int) -> dict:
    """The {variables} of a giveaway's message."""
    Ends = Aware(gw["ends_at"])
    Winners = gw.get("winners") or []
    State = {"active": "En curso", "ended": "Terminado", "cancelled": "Cancelado"}[gw["status"]]
    Bonus = " · ".join(f"<@&{B['role']}> x{B['x']:g}" for B in gw.get("bonuses") or [])
    Needed = Required(gw)
    Blocked = ", ".join(f"<@&{R}>" for R in gw.get("blocked") or [])
    return {
        "premio": gw["prize"],
        "descripcion": gw.get("description") or "",
        "ganadores": str(gw["winners_count"]),
        "ganadores_lista": " ".join(f"<@{U}>" for U in Winners) if Winners else ("por decidir" if gw["status"] == "active" else "nadie"),
        "fin": f"<t:{int(Ends.timestamp())}:R>",
        "fin_fecha": f"<t:{int(Ends.timestamp())}:f>",
        "anfitrion": f"<@{gw['host']}>",
        "participantes": Coins(participants),
        "costo": f"{Coins(gw['cost'])} monedas" if gw.get("cost") else "gratis",
        "requisitos": Needed,
        "bloqueados": Blocked,
        "bonus": Bonus,
        "estado": State,
        "antiguedad": " · ".join(X for X in (f"cuenta de {gw['min_account_days']} días" if gw.get("min_account_days") else "",
                                              f"{gw['min_member_days']} días en el servidor" if gw.get("min_member_days") else "") if X),
        "reclamo": f"{gw['claim_hours']} h para reclamar" if gw.get("claim_hours") else "",
        "premios_auto": AutoPrizeText(gw),
        "premio_mano": gw.get("manual_prize") or "",
        "frase": gw.get("phrase") or "",
        "id": gw["_id"],
        "unix": str(int(Ends.timestamp())),
        "banner": gw.get("banner") or "",
        "entrada_frase": f"la entrada cuesta **{Coins(gw['cost'])}** monedas" if gw.get("cost") else "no cuesta nada",
        "como_participar": HowToJoin(gw),
        "condiciones": "\n".join(gw.get("conditions") or []),
    }


def HowToJoin(gw: dict) -> str:
    """The team template's "Cómo participar" list, from what the giveaway really asks."""
    from core.fun_templates import Lines

    Items = ["**Pulsa Participar** abajo para entrar al sorteo." + (f" La entrada cuesta **{Coins(gw['cost'])}** monedas." if gw.get("cost") else "")]
    if gw.get("required"):
        Items.append("**Necesitas** " + Required(gw))
    if gw.get("blocked"):
        Items.append("**No pueden** " + ", ".join(f"<@&{R}>" for R in gw["blocked"]))
    Age = [X for X in (f"cuenta de {gw['min_account_days']} días" if gw.get("min_account_days") else "",
                       f"{gw['min_member_days']} días en el servidor" if gw.get("min_member_days") else "") if X]
    if Age:
        Items.append("**Antigüedad:** " + " · ".join(Age))
    Items += [f"**{C}**" for C in gw.get("conditions") or []]
    if gw.get("bonuses"):
        Items.append("**Más suerte:** " + " · ".join(f"<@&{B['role']}> x{B['x']:g}" for B in gw["bonuses"]))
    return Lines(Items)


def DefaultDesign(gw: dict, banner: str, color: int) -> list[dict]:
    """The default message (raw Components V2), different while running and once it's over."""
    Items = []
    if banner:
        Items.append({"type": 12, "items": [{"media": {"url": banner}}]})
    if gw["status"] == "active":
        Items.append({"type": 10, "content": "## {premio}" + ("\n{descripcion}" if gw.get("description") else "")})
        Items.append({"type": 14, "divider": True, "spacing": 1})
        Lines = ["**Termina** {fin} · {fin_fecha}", "**Ganadores** {ganadores} · **Participantes** {participantes}", "**Organiza** {anfitrion}"]
        if gw.get("cost"):
            Lines.append("**Entrada** {costo}")
        if gw.get("required"):
            Lines.append("**Necesitas** {requisitos}")
        if gw.get("blocked"):
            Lines.append("**No pueden** {bloqueados}")
        if gw.get("bonuses"):
            Lines.append("**Más suerte** {bonus}")
        if gw.get("min_account_days") or gw.get("min_member_days"):
            Lines.append("**Antigüedad** {antiguedad}")
        if AutoPrizeText(gw):
            Lines.append("**Se entrega solo** {premios_auto}")
        if gw.get("manual_prize"):
            Lines.append("**Entrega {anfitrion}** {premio_mano}")
        if gw.get("claim_hours"):
            Lines.append("**Reclamar** el ganador tiene {reclamo}; si no, se repite")
        Items.append({"type": 10, "content": "\n".join(Lines)})
        Items.append({"type": 14, "divider": False, "spacing": 1})
        Items.append({"type": 10, "content": "-# {frase}"})
    else:
        Title = "## ~~{premio}~~" if gw["status"] == "cancelled" else "## {premio}"
        Items.append({"type": 10, "content": Title})
        Items.append({"type": 14, "divider": True, "spacing": 1})
        if gw["status"] == "cancelled":
            Items.append({"type": 10, "content": "**Sorteo cancelado.** Se devolvieron las entradas pagadas.\n-# {participantes} participantes"})
        else:
            Items.append({"type": 10, "content": "**Ganadores** {ganadores_lista}\n**Organizó** {anfitrion}\n-# Terminó {fin} · {participantes} participantes"})
    Items.append({"type": 10, "content": "{botones}"})
    return [{"type": 17, "accent_color": color, "components": Items}]


def Buttons(gw: dict, participants: int) -> list[dict]:
    """The action row LOJI adds to the design."""
    Id = gw["_id"]
    if gw["status"] == "active":
        Join = {"type": 2, "style": 3, "custom_id": f"gw:join:{Id}", "label": f"Participar · {Coins(participants)}"}
        if gw.get("cost"):
            Join["label"] = f"Participar ({Coins(gw['cost'])}) · {Coins(participants)}"
    else:
        Join = {"type": 2, "style": 2, "custom_id": f"gw:join:{Id}", "label": "Cancelado" if gw["status"] == "cancelled" else "Terminado", "disabled": True}
    return [{"type": 1, "components": [Join, {"type": 2, "style": 2, "custom_id": f"gw:info:{Id}", "label": "Info"}]}]


def Components(gw: dict, participants: int) -> list[dict]:
    """The components of the giveaway message (its design + LOJI's buttons). Raises ValueError."""
    from core.community import Color, FillJson, ParseCardJson
    from core.fun_templates import DropMedia
    from core.ticket_v2 import Assemble

    Design = ParseCardJson(gw["json"]) if gw.get("json") else DefaultDesign(gw, gw.get("banner") or "", Color(gw.get("color") or "#BBA896", 0xBBA896))
    return Assemble(DropMedia(FillJson(Design, Values(gw, participants))), Buttons(gw, participants))
