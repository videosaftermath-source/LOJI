"""
The VIP page: the three ways to support the server, read live from the bot's own settings so the website says
exactly what Discord says.

- Paid tiers (Ícono, Estrella, Leyenda): the texts, prices, banners and colors of /config → VIP (core.vip).
- Boosters: the economy's booster perks (/config → Economía → Boosters), plus the booster icons and colors.
- Tag and vanity: the supporters' perks (/config → Vanity y tag) and the "TAG & VANITY" benefits of their card.

Anyone logged in can see it; it also says which ones you have.
"""

import re

from core import vip as V

EMOJI = re.compile(r"<a?:\w+:\d+>|:[A-Za-z0-9_]+:")


def Clean(text: str) -> str:
    """Discord-only bits out: custom emojis (:ESS_x: or <:x:id>), headings and small-text markers."""
    T = EMOJI.sub("", text or "")
    T = re.sub(r"^\s*(#{1,3}|-#)\s*", "", T, flags=re.MULTILINE)
    return re.sub(r"[ \t]{2,}", " ", T).strip()


def Sections(text: str) -> dict:
    """A tier's text -> {"intro", "sections": [{"title", "items"}], "note"} (items keep **bold**)."""
    Intro, Out, Note, Current = [], [], None, None
    for Raw in (text or "").splitlines():
        Line = Clean(Raw)
        if not Line:
            continue
        if Line.startswith("✦") and Line.endswith("✦") and len(Line) > 2:
            Note = Line.strip("✦ ").strip()
        elif Line.startswith("✦"):
            if Current is None:
                Current = {"title": None, "items": []}
                Out.append(Current)
            Current["items"].append(Line.lstrip("✦ ").strip())
        elif re.fullmatch(r"\*\*[^*]+\*\*", Line):
            Current = {"title": Line.strip("*"), "items": []}
            Out.append(Current)
        elif not Out:
            Intro.append(Line)
        else:
            Out[-1]["items"].append(Line)
    return {"intro": " ".join(Intro), "sections": Out, "note": Note}


def Lines(text: str) -> list[dict]:
    """A card's benefits (one per line, an emoji first) -> [{"icon", "text"}], without the heading line."""
    Out = []
    for Raw in (text or "").splitlines():
        Line = EMOJI.sub("", Raw).strip()
        if not Line or "__" in Line or Line.lower().startswith(("🏆", "🔓")):
            continue
        Icon, _, Rest = Line.partition(" ")
        if Rest and not Icon[:1].isalnum() and not Icon.startswith("*"):
            Out.append({"icon": Icon, "text": Rest.strip()})
        else:
            Out.append({"icon": None, "text": Line})
    return Out


def Num(x) -> str:
    return f"{int(x):,}".replace(",", ".")


def Percent(x) -> str:
    return f"+{float(x) * 100:.0f}%"


def Times(x) -> str:
    return f"x{float(x):g}"


class WebVip:
    def __init__(self, db, guild, economy_config):
        """guild() -> the server; economy_config() -> the economy settings (for the booster perks)."""
        self.db = db
        self.guild = guild
        self.economy_config = economy_config

    async def Page(self, viewer) -> dict:
        from core.community import Community
        from core.economy.boost import IsBooster
        from core.supporters import Supporters

        Guild = self.guild()
        C = await Community(self.db).Get(Guild.id)
        S = C["vip"]
        Mine = V.Highest([R.id for R in getattr(viewer, "roles", [])], S)

        Tiers = []
        for T in V.ORDER:
            Info = V.TIERS[T]
            Tiers.append({
                "key": T, "name": Info["name"], "price": S.get(f"price_{T}") or Info["price"],
                "color": S.get(f"color_{T}") or "#BBA896", "banner": S.get(f"banner_{T}") or None,
                **Sections(S.get(f"text_{T}") or V.TEXTS[T]),
                "mine": Mine == T,
            })

        Eco = await self.economy_config()
        B = Eco["booster"]
        Booster = []
        if B["enabled"]:
            Booster += [
                {"icon": "🪙", "text": f"**{Times(B['multiplier'])}** en todo lo que ganas con trabajar, diario, chat y voz"},
                {"icon": "🍀", "text": f"**{Percent(B['gacha_luck'])}** de suerte en el gacha: la legendaria y la épica salen más"},
            ]
            if int(B["reward"]) > 0:
                Booster.append({"icon": "🎁", "text": f"**{Num(B['reward'])}** monedas de regalo al boostear, una vez por boost"})
        if await self.db["icon_panels"].count_documents({"guild_id": Guild.id}):
            Booster.append({"icon": "🚀", "text": "**Iconos boosters**: roles con iconografía exclusiva para tu perfil"})
        Colors = len(C["colors"].get("roles") or [])
        if Colors:
            Booster.append({"icon": "🌈", "text": f"**{Colors} colores degradados** exclusivos para tu nombre"})
        Booster.append({"icon": "✦", "text": "Los VIP **Estrella** y **Leyenda** también tienen todo esto"})

        Sup = await Supporters(self.db).Get(Guild.id)
        State = await Supporters(self.db).State(Guild.id, viewer.id)
        Tag = Lines(C["welcome"].get("benefits") or "")
        if Sup["enabled"]:
            Tag += [
                {"icon": "🪙", "text": f"**{Times(Sup['multiplier'])}** en lo que ganas en la economía (se suma al de booster)"},
                {"icon": "🍀", "text": f"**{Percent(Sup['gacha_luck'])}** de suerte en el gacha"},
            ]
            if int(Sup["reward"]) > 0:
                Tag.append({"icon": "🎁", "text": f"**{Num(Sup['reward'])}** monedas de bienvenida, una sola vez por cuenta"})

        return {
            "server": getattr(Guild, "name", "LOJI"),
            "kofi": S.get("kofi") or None,
            "footer": Clean(S.get("footer") or "").strip("✦ ").strip() or None,
            "tiers": Tiers,
            "booster": {"enabled": bool(B["enabled"]), "banner": C["colors"].get("banner") or None, "perks": Booster,
                        "mine": IsBooster(viewer)},
            "tag": {"enabled": bool(Sup["enabled"]), "vanity": Sup.get("vanity"), "perks": Tag,
                    "mine": bool(State.get("tag") or State.get("vanity"))},
        }
