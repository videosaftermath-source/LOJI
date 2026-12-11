"""
Pets on the website (the "Mascotas" tab): the same pets, care, levels, evolution and income as /mascota in Discord,
through core.economy.pets, so both sides always agree.

What the website adds:
- care for any of your pets, not only the active one (same prices and waits);
- sell a pet to LOJI (not the active one, nor your last one);
- repeated pets come as cards: give them to the pet (XP) or sell them;
- foods to pick from when feeding. They only change the drawing: every food costs and fills the same as /mascota.
"""

from datetime import datetime, timezone

from core.economy import boost
from core.economy.constants import ARCHETYPES, MODULE, RARITIES
from core.economy.gacha import ORDER
from core.economy.pets import PerkText, PetError
from core.economy.rewards import Aware
from core.economy.service import EconomyError, InsufficientFunds
from core.web.gacha import PIXEL_PETS, Art, PetArt, Plain

# id, name (all the same: the food in /mascota)
FOODS = [("fresa", "Fresa"), ("brocoli", "Brócoli"), ("zanahoria", "Zanahoria"), ("pescado", "Pescado"),
         ("onigiri", "Onigiri"), ("galleta", "Galleta")]
FOOD_IDS = {F for F, _ in FOODS}
MAX_CARDS_AT_ONCE = 100


class WebPetsError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def Iso(when) -> str | None:
    When = Aware(when)
    return When.isoformat() if When else None


def Picture(species: dict | None) -> str | None:
    S = species or {}
    return S.get("image") or PetArt(S.get("art")) or Art(S.get("emoji"), "🐾")


def Happy(species: dict | None) -> str | None:
    """The same sprite with its eyes closed in delight (for petting and eating), if it has one."""
    Name = (species or {}).get("art")
    if Name and PetArt(Name) and (PIXEL_PETS / f"{Name}_happy.png").exists():
        return f"/gacha/{Name}_happy.png"
    return None


class WebPets:
    def __init__(self, eco, eco_config):
        self.eco = eco
        self.eco_config = eco_config

    @property
    def pets(self):
        return self.eco.pets

    async def Enabled(self, config: dict | None) -> bool:
        return bool(((config or {}).get("Modules") or {}).get(MODULE))

    async def Describe(self, guild_id: int, pet: dict, active: str | None, config: dict) -> dict | None:
        View = await self.pets.View(pet, config)
        if not View:
            return None
        S, Settings = View.species, config["pets"]
        Now = datetime.now(timezone.utc)
        Ready = {}
        for Kind in ("food", "play"):
            Last = Aware((pet.get("last_care") or {}).get(Kind))
            At = Last.timestamp() + Settings["care_cooldown"] if Last else 0
            Ready[Kind] = datetime.fromtimestamp(At, timezone.utc).isoformat() if At > Now.timestamp() else None
        Evolve = None
        if S.get("evolves_to") and not S.get("exclusive"):
            Target = await self.pets.GetSpecies(guild_id, S["evolves_to"])
            if Target and not Target.get("exclusive"):
                Evolve = {"name": Target["name"], "art": Picture(Target), "level": int(S.get("evolve_level") or 0),
                          "price": await self.pets.Cost(guild_id, Settings["evolve_price"], config)}
        Archetype = ARCHETYPES.get(S.get("archetype")) or {}
        return {
            "id": pet["pet_id"],
            "name": pet.get("nickname") or S["name"],
            "nickname": pet.get("nickname"),
            "species": S["name"],
            "species_id": S["species_id"],
            "description": S.get("description") or "",
            "art": Picture(S),
            "happy": Happy(S),
            "pixel": bool(PetArt(S.get("art"))) and not S.get("image"),
            "rarity": S["rarity"],
            "archetype": Plain(Archetype.get("label", "")),
            "earner": Archetype.get("bonus") == "income",
            "perk": PerkText(S["archetype"], View.perk, config) if S.get("archetype") in ARCHETYPES else "",
            "level": View.level,
            "max_level": Settings["max_level"],
            "xp": View.xp,
            "xp_next": View.xp_next,
            "hunger": round(View.hunger, 1),
            "happiness": round(View.happiness, 1),
            "care": round(View.care, 3),
            "ready": Ready,
            "evolve": Evolve,
            "sell": await self.pets.SellPrice(guild_id, S, View.level, config),
            "active": pet["pet_id"] == active,
            "obtained": Iso(pet.get("obtained_at")),
        }

    async def Lobby(self, member, bot_config: dict | None) -> dict:
        Config = await self.eco_config()
        G, U = member.guild.id, member.id
        Active = await self.pets.ActiveId(G, U)
        List = [D for P in await self.pets.List(G, U) if (D := await self.Describe(G, P, Active, Config))]
        List.sort(key=lambda P: (not P["active"], -ORDER.index(P["rarity"]), -P["level"], P["name"]))
        Owned = {P["species_id"] for P in List}
        Cards = []
        for Sid, Count in (await self.pets.Cards(G, U)).items():
            S = await self.pets.GetSpecies(G, Sid)
            if S:
                Cards.append({"species_id": Sid, "name": S["name"], "art": Picture(S), "pixel": bool(PetArt(S.get("art"))) and not S.get("image"),
                              "rarity": S["rarity"], "count": Count, "price": await self.pets.CardPrice(G, S, Config),
                              "owned": Sid in Owned})
        Cards.sort(key=lambda C: (-ORDER.index(C["rarity"]), C["name"]))
        Settings = Config["pets"]
        return {
            "enabled": await self.Enabled(bot_config),
            "balance": await self.eco.economy.PeekBalance(G, U),
            "currency": Config["currency"],
            "prices": {"food": await self.pets.Cost(G, Settings["food_price"], Config),
                       "play": await self.pets.Cost(G, Settings["play_price"], Config)},
            "amounts": {"food": Settings["food_amount"], "play": Settings["play_amount"]},
            "card_xp": Settings["xp_duplicate"],
            "foods": [{"id": F, "name": N} for F, N in FOODS],
            "rarities": {K: {"label": V["label"], "color": f"#{V['color']:06x}"} for K, V in RARITIES.items()},
            "pets": List,
            "cards": Cards,
        }

    async def Act(self, member, bot_config: dict | None, action: str, body: dict) -> dict:
        if not await self.Enabled(bot_config):
            raise WebPetsError("La economía está apagada en el servidor.", 403)
        Config = await self.eco_config()
        G, U = member.guild.id, member.id
        Pet = str(body.get("pet") or "") or None
        Out: dict = {}
        try:
            if action in ("food", "play"):
                if not Pet:
                    raise WebPetsError("Elige una mascota.")
                if action == "food" and body.get("food") and body["food"] not in FOOD_IDS:
                    raise WebPetsError("Esa comida no existe.")
                View, Old, New = await self.pets.Care(G, U, action, Config, pet_id=Pet)
                Out = {"gained": View.gained, "level_up": New > Old, "level": New}
            elif action == "active":
                if not Pet:
                    raise WebPetsError("Elige una mascota.")
                await self.pets.SetActive(G, U, Pet)
            elif action == "rename":
                if not Pet:
                    raise WebPetsError("Elige una mascota.")
                Renamed = await self.pets.Rename(G, U, str(body.get("name") or ""), pet_id=Pet)
                Out = {"name": Renamed.get("nickname")}
            elif action == "evolve":
                if not Pet:
                    raise WebPetsError("Elige una mascota.")
                Old, New = await self.pets.Evolve(G, U, Config, pet_id=Pet)
                Out = {"from": Old["name"], "to": New["name"]}
            elif action == "collect":
                Amount, Hours, _ = await self.pets.Collect(G, U, Config, boost.EarningsMultiplier(member, Config))
                Out = {"paid": Amount, "hours": round(Hours, 1)}
            elif action == "sell":
                if not Pet:
                    raise WebPetsError("Elige una mascota.")
                Species, Paid = await self.pets.Sell(G, U, Pet, Config)
                Out = {"paid": Paid, "species": Species["name"]}
            elif action in ("cards-use", "cards-sell"):
                Sid = str(body.get("species") or "")
                try:
                    Count = int(body.get("count") or 1)
                except (TypeError, ValueError):
                    raise WebPetsError("Número de cartas no válido.")
                if not Sid or not 1 <= Count <= MAX_CARDS_AT_ONCE:
                    raise WebPetsError("Número de cartas no válido.")
                if action == "cards-use":
                    _, Old, New, Gained = await self.pets.UseCards(G, U, Sid, Count, Config)
                    Out = {"gained": Gained, "level_up": New > Old, "level": New}
                else:
                    Out = {"paid": await self.pets.SellCards(G, U, Sid, Count, Config)}
            else:
                raise WebPetsError("Acción no válida.", 404)
        except InsufficientFunds as e:
            raise WebPetsError(f"No te alcanza: tienes {e.balance:,}.".replace(",", "."), 402)
        except (PetError, EconomyError) as e:
            raise WebPetsError(str(e))
        return {"done": Out, **await self.Lobby(member, bot_config)}

