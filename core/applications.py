"""
Staff applications: one ticket panel becomes the application panel.

1. The ticket opens: LOJI posts the application message (the server's own embed/Components V2 JSON, or a default)
   with a "📨 Enviar postulación" button.
2. The applicant answers in the ticket and presses the button: LOJI confirms, then checks the slots of the entry
   rank (by default 8 helpers, counted by who has the role).
   - Full: "Avísame cuando haya cupo" (waiting list; DM when a slot frees up, the ticket closes) or "Cerrar ticket".
   - Free: the application card goes to a private review channel: member, time in the server, points (this week
     and last week), and if they were staff before, their sanctions, staff notes and old profile. Approve / Reject.
3. Only the reviewer roles (Consejo Supremo and Shogun) decide. Reject: DM with the reason, ticket closed.
   Approve: the roles, a welcome DM, ticket closed.

Staff notes (/note staff) are kept here too: only the reviewer roles write and read them.

Pure logic here (no Discord), so it can be tested.
"""

import json
import re

NOTES = "staff_notes"  # {"guild_id", "user_id", "author", "text", "at"}
WAITLIST = "staff_waitlist"  # {"guild_id", "user_id", "since", "notified"}
NOTE_MAX = 900
ANSWER_MAX = 3500

WELCOME = (
    "Hola {usuario}, te doy la bienvenida como nuevo **helper** de **{servidor}**.\n\n"
    "El departamento de Moderación está a cargo de hgarzito junto con <@599778041740132352>, <@1249604378328043681> y "
    "<@1416244056320643113>. Esperamos que tu experiencia formando parte del staff sea agradable y enriquecedora, que "
    "encuentres un espacio en el que puedas desenvolverte con comodidad y que no tengas inconvenientes durante tu estadía.\n\n"
    "Como seguramente ya habrás notado, nuestro servidor está atravesando una etapa mucho más liberal y flexible que en el "
    "pasado. Lo que queremos transmitirte con esto es que, como miembro del staff, tu prioridad debe ser fomentar la "
    "actividad, mantener un buen ambiente y procurar que la comunidad siga creciendo, antes que centrarte exclusivamente "
    "en sancionar comportamientos.\n\n"
    "Todo el contenido necesario sobre cómo nos manejamos está en <#1573578594767343677> y <#1518709662868832326>. "
    "Cualquier inconveniente o duda, consulta con un <@&1397259500125425675> en adelante.\n"
    "-# Respetar la <#1397340297872146528> es OBLIGATORIO."
)

INTRO = {
    "embeds": [{
        "title": "Postulación al staff",
        "description": (
            "Gracias por querer formar parte del staff. Responde **en este canal** a estas preguntas, con calma:\n\n"
            "**1.** ¿Cuántos años tienes?\n"
            "**2.** ¿Por qué quieres ser parte del staff?\n"
            "**3.** ¿Tienes experiencia moderando? ¿Dónde?\n"
            "**4.** ¿Cuántas horas al día puedes estar activo/a?\n"
            "**5.** Un usuario insulta a otro en el chat general. ¿Qué haces?\n\n"
            "Cuando termines, pulsa **📨 Enviar postulación**."
        ),
        "color": 0x960C12,
    }]
}

SETTINGS = {
    "enabled": False,
    "panel": None,  # the ticket panel's name
    "review_channel": None,
    "slot_role": None,  # the entry rank whose slots are counted (helpers)
    "slots": 8,
    "roles": [],  # given on approval
    "reviewers": [],  # who approves, rejects and handles staff notes
    "intro": None,  # the application message as JSON (embeds or Components V2); None = INTRO
    "welcome": WELCOME,
}

# El Sótano Social's application form (their own embed).
SOTANO_INTRO = {
    "embeds": [
        {
            "title": "𝐹𝑂𝑅𝑀𝑈𝐿𝐴𝑅𝐼𝑂 𝐷𝐸 𝑃𝑂𝑆𝑇𝑈𝐿𝐴𝐶𝐼𝑂́𝑁",
            "description": "## ❖ I. INFORMACIÓN GENERAL 「基本情報」\n\n* **Nombre o nickname:**\n\n* **Edad / País / Zona horaria:**\n\n* **Tiempo aproximado en el servidor:**\n\n* **Horarios de conexión habituales:**\n\n* **Idiomas que manejas:**\n\n\n\n## ❖ II. PERFIL DEL POSTULANTE 「人物評価」\n\n1. Haz una breve presentación sobre ti:\n\n2. ¿Por qué deseas formar parte del Departamento de Moderación?\n\n3. ¿Qué cualidades crees que aportarías al equipo?\n\n4. ¿Cuál consideras que es tu mayor defecto como moderador?\n\n5. ¿Qué esperas aprender si eres aceptado?\n\n\n\n## ❖ III. MADUREZ Y COMPROMISO 「適性評価」\n\n*(Responde con un \"Sí\" o \"No\" y explica brevemente tu postura)*\n\n* ¿Te consideras una persona emocionalmente estable?\n\n* ¿Eres capaz de mantener la calma frente a insultos o provocaciones?\n\n* ¿Te comprometes a actuar con imparcialidad si el involucrado es tu amigo?\n\n* ¿Estás dispuesto a aceptar correcciones de tus superiores y respetar el conducto regular?\n\n* ¿Puedes trabajar en equipo sin generar conflictos innecesarios?\n\n* ¿Tienes la autenticación en dos pasos (A2F) activada?\n\n\n\n## ❖ IV. CONOCIMIENTOS TÉCNICOS & EXPERIENCIA\n\n* ¿Sabes utilizar comandos de moderación y bots en general?\n\n* ¿Sabes atender tickets y redactar registros de sanciones correctamente?\n\n* ¿Has sido staff en otros servidores? *(Indica: Servidor, Cargo, Tiempo y Motivo de salida)*\n\n*Para postularte, copia este formato, rellena tus respuestas y envíalo en este mismo ticket. Cuando termines, pulsa* **📨 Enviar postulación**.",
            "color": 1449535,
            "image": {
                "url": "https://cdn.discordapp.com/attachments/1316982499456450652/1524601685039911165/generic_elections.png?ex=6b2b3077&is=6b29def7&hm=3350d7afe4db46cad56ccd7317f7f3ffe47a93f6176ff7aeef6cebbe842e0eb8&"
            },
            "thumbnail": {
                "url": "https://cdn.imgchest.com/files/dc74fb109eba.png"
            }
        }
    ]
}

# El Sótano Social: what the server asked for, so it works as soon as the panel and the review channel are chosen.
SEEDS = {
    1277841018825478164: {
        "slot_role": 1483975477096878101,
        "slots": 8,
        "roles": [1457218842383351920, 1483975477096878101],
        "reviewers": [1396954670592950384, 1396954583686844477],
        "intro": json.dumps(SOTANO_INTRO, ensure_ascii=False),
    }
}


def Defaults(guild_id: int) -> dict:
    return {**SETTINGS, **SEEDS.get(guild_id, {})}


def TicketKey(text: str):
    """Ticket ids are 10-letter strings (old Birb ones can be Mongo ObjectIds)."""
    if len(text) == 24 and all(C in "0123456789abcdef" for C in text):
        from bson import ObjectId

        return ObjectId(text)
    return text


def RankHolders(members, rank_ids: set[int], role_id: int) -> list:
    """Who counts for a rank's slots: those whose HIGHEST rank of the staff list is that one (like the staff list
    shows them). Ranks aren't taken away on promotion, so a moderator still wearing helper isn't a helper."""
    Out = []
    for M in members:
        Mine = [R for R in getattr(M, "roles", []) if R.id in rank_ids or R.id == role_id]
        if Mine and max(Mine, key=lambda R: R.position).id == role_id:
            Out.append(M)
    return Out


def FreeSlots(holders: int, slots: int) -> int:
    return max(0, int(slots) - int(holders))


def IsReviewer(role_ids: set[int], s: dict) -> bool:
    return bool(set(s.get("reviewers") or []) & set(role_ids))


def RolesAsNames(text: str, names: dict[int, str]) -> str:
    """Role mentions don't work in DMs (they show as "@unknown-role"): use the role's name in bold instead."""
    return re.sub(r"<@&(\d+)>", lambda M: f"**@{names.get(int(M.group(1)), 'rol')}**", text)


def Duration(days: float) -> str:
    Days = int(days)
    if Days < 1:
        return "menos de un día"
    if Days < 60:
        return f"{Days} día{'s' if Days != 1 else ''}"
    Months = Days // 30
    if Months < 24:
        return f"{Months} meses"
    return f"{Days // 365} años y {(Days % 365) // 30} meses"


def CleanAnswer(lines: list[str]) -> str:
    Text = "\n".join(L.strip() for L in lines if L and L.strip())
    return Text[:ANSWER_MAX] + ("…" if len(Text) > ANSWER_MAX else "")


def SanctionLine(inf: dict) -> str:
    When = inf.get("timestamp")
    Date = f"<t:{int(When.timestamp())}:d>" if hasattr(When, "timestamp") else "¿?"
    Void = " ~~anulada~~" if inf.get("voided") else ""
    Reason = str(inf.get("reason") or "sin motivo")[:80]
    return f"• **{inf.get('action') or '¿?'}**{Void} · {Date} · {Reason}"
