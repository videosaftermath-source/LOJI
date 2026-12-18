"""
The growth team's own designs (Components V2), with LOJI's {variables} in place of their [BLANKS]:

  [PREMIO] -> {premio}   [HOST] -> {anfitrion}   [NÚMERO] -> {ganadores}   <t:[UNIX]:F> -> <t:{unix}:F>
  the image -> {banner} (the link chosen when creating; with no link the image goes away)
  the "Cómo participar / Cómo ganar" list -> {como_participar} / {como_ganar}, written by LOJI from the options
  (the button, the requirements, the keyword…), so it always says what really happens.

The "@everyone" line of the originals is not in the design: LOJI sends the ping as its own message when the
creator chooses to ping (so nobody is pinged by a preview or an edit).
"""

import json

ROCKET = "<:ESS_cohete:1574488255531982868>"
SEAL = "<:ESS_sello:1573225703795589220>"
TEXT = "<:ESS_texto:1573224502534348923>"
WARN = "<:ESS_aviso:1573225819638341672>"
BUNNY = "<a:ESS_cutebunny:1455587033840881850>"
ACCENT = 12298390


def _design(title: str, intro: str, details: str, how_title: str, how: str, footer: str) -> str:
    return json.dumps({"components": [{
        "type": 17, "accent_color": ACCENT, "components": [
            {"type": 12, "items": [{"media": {"url": "{banner}"}}]},
            {"type": 14, "divider": True, "spacing": 2},
            {"type": 10, "content": f"# {ROCKET} {title}\n{intro}"},
            {"type": 14, "divider": True, "spacing": 1},
            {"type": 10, "content": f"## {SEAL} Detalles\n{details}"},
            {"type": 14, "divider": True, "spacing": 1},
            {"type": 10, "content": f"## {TEXT} {how_title}\n{how}"},
            {"type": 14, "divider": True, "spacing": 1},
            {"type": 10, "content": f"-# {WARN} {footer} {BUNNY}"},
            {"type": 10, "content": "{botones}"},
        ],
    }]}, ensure_ascii=False, indent=2)


GIVEAWAY = _design(
    "¡Sorteo en el Sótano!",
    "-# Organiza {anfitrion}\n\nEsta vez nos ponemos generosos: sorteamos **{premio}** entre la comunidad. Participar es fácil y {entrada_frase}.",
    "╭・**Premio:** {premio}\n┊\n┊・**Ganadores:** {ganadores}\n┊\n┊・**Termina:** <t:{unix}:F>\n┊\n╰・**Cuenta regresiva:** <t:{unix}:R>",
    "Cómo participar", "{como_participar}",
    "El ganador se anuncia en este canal y tiene **24 horas** para reclamar su premio por ticket. ¡Suerte a todos!",
)

DROP = _design(
    "¡Drop en el chat!",
    "-# {lema}\n\nVamos a soltar **{premio}** en el chat. {intro}",
    "╭・**Premio:** {premio}\n┊\n┊・**Dónde:** {canal}\n┊\n╰・**Cuándo:** <t:{unix}:R>",
    "Cómo ganar", "{como_ganar}",
    "El ganador reclama su premio por ticket. ¡Que gane el más rápido!",
)


def Lines(items: list[str]) -> str:
    """['a', 'b', 'c'] -> the team's ╭ ┊ ╰ list."""
    Items = [I for I in items if I]
    if not Items:
        return ""
    if len(Items) == 1:
        return f"╰・{Items[0]}"
    Out = [f"╭・{Items[0]}"]
    for I in Items[1:-1]:
        Out += ["┊", f"┊・{I}"]
    return "\n".join(Out + ["┊", f"╰・{Items[-1]}"])


def DropMedia(components):
    """Images whose link came out empty (no {banner}) are removed, and so are the galleries left without images."""
    if isinstance(components, list):
        Out = []
        for C in components:
            C = DropMedia(C)
            if C is not None:
                Out.append(C)
        return Out
    if not isinstance(components, dict):
        return components
    C = dict(components)
    if C.get("type") == 12:
        Items = [I for I in C.get("items") or [] if str((I.get("media") or {}).get("url") or "").strip()]
        if not Items:
            return None
        C["items"] = Items
    if C.get("type") == 11 and not str((C.get("media") or {}).get("url") or "").strip():
        return None
    if C.get("type") == 9 and isinstance(C.get("accessory"), dict) and C["accessory"].get("type") == 11 \
            and not str((C["accessory"].get("media") or {}).get("url") or "").strip():
        return {"type": 10, "content": "\n".join(str(T.get("content", "")) for T in C.get("components") or [])}
    if "components" in C:
        C["components"] = DropMedia(C["components"])
        if C.get("type") == 17:  # a container doesn't start with a line
            while C["components"] and C["components"][0].get("type") == 14:
                C["components"] = C["components"][1:]
    return C
