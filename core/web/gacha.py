"""
Gacha on the website: the same banners, rates, pity, 50/50 and prizes as /gacha in Discord.
Every pull goes through core.economy.gacha (Gacha.DoPull), so money, pity and history stay as one.

Prize pictures: a species' own image if an admin set one; then the pixel-art sprite of the bundled species
(web/public/gacha/, the same as on the Discord cards); otherwise the 3D version of its emoji
(Microsoft Fluent Emoji, MIT) or the Discord image of a custom emoji.
"""

import json
import math
import re
import time
from pathlib import Path
from urllib.parse import quote

from core.economy.boost import GachaSettings, IsBooster
from core.economy.constants import ARCHETYPES, MODULE, RARITIES
from core.economy.gacha import ORDER, LegendaryRate
from core.economy.rewards import Aware
from core.economy.service import EconomyError, InsufficientFunds

FLUENT = "https://cdn.jsdelivr.net/gh/microsoft/fluentui-emoji@1ffb34c752ecf5d402f04cfb4b392c77f57c54bc/assets/"
EMOJI_3D: dict[str, str] = json.loads((Path(__file__).parent / "emoji3d.json").read_text("utf-8"))
CUSTOM = re.compile(r"^<(a?):(\w+):(\d+)>$")
COUNTS = (1, 10)


class WebGachaError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


PIXEL_PETS = Path(__file__).resolve().parents[2] / "web" / "public" / "gacha"


def PetArt(name: str | None) -> str | None:
    """The pixel-art sprite of a bundled species (web/public/gacha/<name>.png), the same drawing as on the cards."""
    if name and name.replace("_", "").replace("-", "").isalnum() and (PIXEL_PETS / f"{name}.png").exists():
        return f"/gacha/{name}.png"
    return None


def Art(emoji: str | None, fallback: str = "🎁") -> str | None:
    """Picture for an emoji: the Discord image of a custom one, or the 3D Fluent version."""
    Text = (emoji or "").strip()
    Match = CUSTOM.match(Text)
    if Match:
        return f"https://cdn.discordapp.com/emojis/{Match.group(3)}.{'gif' if Match.group(1) else 'webp'}?size=256"
    for Candidate in (Text, Text.replace("️", ""), fallback):
        Path_ = EMOJI_3D.get(Candidate.replace("️", "")) if Candidate else None
        if Path_:
            return FLUENT + quote(Path_)
    return None


def Plain(label: str) -> str:
    """'🌾 Farmeador' -> 'Farmeador'."""
    return label.split(" ", 1)[1] if " " in label else label


def Iso(value) -> str:
    return Aware(value).isoformat()


class WebGacha:
    def __init__(self, db, eco, eco_config, progress=None):
        """progress: (user_id, count) -> None, counts the pulls for quests like in Discord."""
        self.db = db
        self.eco = eco
        self.eco_config = eco_config
        self.progress = progress
        self.cooldowns: dict[tuple[int, int], float] = {}

    async def Enabled(self, config: dict | None) -> bool:
        return bool(((config or {}).get("Modules") or {}).get(MODULE))

    async def Prize(self, guild_id: int, prize: dict, config: dict) -> dict:
        """How a prize of the pool looks on the website."""
        Out = {"key": prize.get("key"), "type": prize["type"], "rarity": prize["rarity"], "featured": bool(prize.get("featured"))}
        if prize["type"] == "pet":
            S = await self.eco.pets.GetSpecies(guild_id, prize["ref"])
            Out["name"] = S["name"] if S else "Mascota perdida"
            Out["art"] = (S.get("image") if S else None) or PetArt(S.get("art") if S else None) or Art(S.get("emoji") if S else None, "🐾")
            Out["subtitle"] = f"Mascota · {Plain(ARCHETYPES[S['archetype']]['label'])}" if S and S.get("archetype") in ARCHETYPES else "Mascota"
            Out["description"] = (S or {}).get("description") or ""
        elif prize["type"] == "item":
            I = await self.eco.shop.Get(guild_id, prize["ref"])
            Out["name"] = I["name"] if I else "Item perdido"
            Out["art"] = Art(I.get("emoji") if I else None, "📦")
            Out["subtitle"] = "Item"
            Out["description"] = (I or {}).get("description") or ""
        else:
            Amount = int(prize.get("amount") or 0)
            Currency = config["currency"]
            Out["name"] = f"{Amount:,}".replace(",", ".") + f" {Currency['name']}"
            Out["art"] = Art(Currency.get("emoji"), "🪙")
            Out["subtitle"] = Currency["name"].capitalize()
            Out["amount"] = Amount
        return Out

    def PityView(self, pity, settings: dict) -> dict:
        return {
            "legendary": pity.since_legendary, "hard_pity": settings["hard_pity"], "soft_pity": settings["soft_pity"],
            "next_chance": round(LegendaryRate(pity.since_legendary + 1, settings), 4),
            "epic": pity.since_epic, "epic_pity": settings["epic_pity"],
            "legendary_guaranteed": pity.legendary_guaranteed, "epic_guaranteed": pity.epic_guaranteed,
            "total": pity.total,
        }

    async def Lobby(self, member, bot_config: dict | None) -> dict:
        Config = await self.eco_config()
        Gacha = self.eco.gacha
        Settings = GachaSettings(member, Config)
        Banners = []
        for B in await Gacha.Active(member.guild.id):
            Pool = [await self.Prize(member.guild.id, P, Config) for P in B.get("pool", [])]
            Pool.sort(key=lambda P: (-ORDER.index(P["rarity"]), not P["featured"], P["name"]))
            Pity = await Gacha.UserPity(member.guild.id, member.id, B["banner_id"])
            Banners.append({
                "id": B["banner_id"], "name": B["name"], "description": B.get("description") or "",
                "cost": await Gacha.PullCost(member.guild.id, B, Config),
                "end": Iso(B["end"]), "pool": Pool, "pity": self.PityView(Pity, Settings),
            })
        Common = max(0.0, 1 - Settings["rate_legendary"] - Settings["rate_epic"] - Settings["rate_rare"])
        Booster = Config["booster"]
        return {
            "enabled": await self.Enabled(bot_config),
            "balance": await self.eco.economy.PeekBalance(member.guild.id, member.id),
            "currency": Config["currency"],
            "cooldown": Config["gacha"]["cooldown"],
            "rates": {"legendary": Settings["rate_legendary"], "epic": Settings["rate_epic"], "rare": Settings["rate_rare"], "common": Common},
            "rarities": {K: {"label": V["label"], "color": f"#{V['color']:06x}"} for K, V in RARITIES.items()},
            "booster": bool(Booster["enabled"] and IsBooster(member) and Booster["gacha_luck"] > 0),
            "booster_luck": Booster["gacha_luck"],
            "banners": Banners,
            "history": await self.History(member),
        }

    async def History(self, member, limit: int = 30) -> list[dict]:
        Docs = await self.eco.gacha.History(member.guild.id, member.id, limit)
        return [{"name": D.get("name", ""), "rarity": D.get("rarity", "common"), "featured": bool(D.get("featured")), "ts": Iso(D["ts"])} for D in Docs]

    async def Pull(self, member, bot_config: dict | None, banner_id: str, body: dict) -> dict:
        if not await self.Enabled(bot_config):
            raise WebGachaError("La economía está desactivada en el servidor.", 403)
        try:
            Count = int(body.get("count", 1))
        except (TypeError, ValueError):
            Count = 0
        if Count not in COUNTS:
            raise WebGachaError("Se tira x1 o x10.")
        Config = await self.eco_config()
        Key = (member.guild.id, member.id)
        Wait = self.cooldowns.get(Key, 0) - time.monotonic()
        if Wait > 0:
            raise WebGachaError(f"Espera {math.ceil(Wait)}s antes de volver a tirar.")
        self.cooldowns[Key] = time.monotonic() + Config["gacha"]["cooldown"]
        try:
            Outcome = await self.eco.gacha.DoPull(member, str(banner_id), Count, Config)
        except InsufficientFunds as e:
            self.cooldowns.pop(Key, None)
            raise WebGachaError(f"No te alcanza: tienes {e.balance:,}.".replace(",", "."))
        except EconomyError as e:
            self.cooldowns.pop(Key, None)
            raise WebGachaError(str(e))
        if self.progress:
            self.progress(member.id, Count)
        Results = []
        for R in Outcome.results:
            Card = await self.Prize(member.guild.id, R.prize, Config)
            Card.update({"name": R.name or Card["name"], "featured": R.featured, "new": R.new, "detail": R.detail})
            Results.append(Card)
        return {
            "banner": Outcome.banner["banner_id"], "count": Count, "paid": Outcome.paid, "balance": Outcome.balance,
            "results": Results, "best": max((R["rarity"] for R in Results), key=ORDER.index),
            "pity": self.PityView(Outcome.pity, GachaSettings(member, Config)),
        }
