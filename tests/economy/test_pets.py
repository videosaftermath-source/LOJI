import math
import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from core.economy.config import Merge
from core.economy.constants import DEFAULT_CONFIG, LEDGER
from core.economy.pets import CapPerk, CareFactor, CurrentCare, LevelFor, PerkValue, PetError, XpToNext
from core.economy.registry import Build
from core.economy.service import EconomyService, InsufficientFunds
from tests.economy.fakes import DB

CONFIG = Merge(DEFAULT_CONFIG, {})
P = CONFIG["pets"]
G = 1
NOW = datetime(2026, 10, 24, 12, tzinfo=timezone.utc)


def run(coro):
    return asyncio.run(coro)


def services():
    s = Build(EconomyService(DB()))
    run(s.Setup())
    run(s.pets.SeedStarter(G))
    return s


# ---- pure logic ----


def test_care_decays_over_time():
    pet = {"hunger": 100, "happiness": 80, "care_at": NOW - timedelta(hours=10)}
    hunger, happiness = CurrentCare(pet, NOW, CONFIG)
    assert hunger == pytest.approx(100 - 10 * P["hunger_decay"])
    assert happiness == pytest.approx(80 - 10 * P["happiness_decay"])
    assert CurrentCare({"hunger": 5, "happiness": 5, "care_at": NOW - timedelta(days=9)}, NOW, CONFIG) == (0, 0)


def test_naive_care_time_from_mongo():
    pet = {"hunger": 100, "happiness": 100, "care_at": (NOW - timedelta(hours=1)).replace(tzinfo=None)}
    assert CurrentCare(pet, NOW, CONFIG)[0] == pytest.approx(100 - P["hunger_decay"])


@pytest.mark.parametrize("hunger,happiness,factor", [(100, 100, 1), (70, 70, 1), (45, 45, 0.5), (20, 20, 0), (0, 0, 0), (100, 0, 0.6)])
def test_care_factor(hunger, happiness, factor):
    assert CareFactor(hunger, happiness) == pytest.approx(factor)


def test_levels():
    assert LevelFor(0, CONFIG) == (1, 0, XpToNext(1, CONFIG))
    assert LevelFor(XpToNext(1, CONFIG), CONFIG)[0] == 2
    assert LevelFor(10**9, CONFIG)[0] == P["max_level"]
    assert LevelFor(10**9, CONFIG)[2] == 0  # nothing left at max


def test_perk_by_rarity_level_and_care():
    common = {"rarity": "common", "archetype": "farmer"}
    legendary = {"rarity": "legendary", "archetype": "farmer"}
    assert PerkValue(common, 1) == pytest.approx(0.03)
    assert PerkValue(legendary, 30) == pytest.approx(0.12 + 0.01 * 29)
    assert PerkValue(legendary, 30, care=0.5) == pytest.approx((0.12 + 0.01 * 29) / 2)
    assert PerkValue(common, 10) > PerkValue(common, 1)
    lucky = {"rarity": "legendary", "archetype": "lucky"}
    assert CapPerk("luck", PerkValue(lucky, 30), CONFIG) == P["max_luck"]


# ---- service ----


def test_seed_catalog_and_evolution_chain():
    s = services()
    species = run(s.pets.AllSpecies(G))
    assert len(species) == 19
    assert run(s.pets.GetSpecies(G, "DOLPHIN"))["evolves_to"] == "EAGLE"  # the gacha-only wolf doesn't steal the chain
    assert run(s.pets.GetSpecies(G, "WOLF"))["rarity"] == "legendary"
    pumpkin = run(s.pets.GetSpecies(G, "PUMPKIN"))
    assert pumpkin["exclusive"] and pumpkin["art"] == "pumpkin" and pumpkin["evolves_to"] is None
    hamster = run(s.pets.GetSpecies(G, "HAMSTER"))
    assert hamster["evolves_to"] == "BEAVER" and hamster["evolve_level"] == 10
    assert run(s.pets.GetSpecies(G, "DRAGON"))["evolves_to"] is None
    assert run(s.pets.SeedStarter(G)) == 0  # loading twice adds nothing


def test_grant_first_pet_becomes_active_and_duplicate_is_a_card():
    s = services()
    pet, new = run(s.pets.Grant(G, 5, "HAMSTER", "test", CONFIG))
    assert new and run(s.pets.ActiveId(G, 5)) == pet["pet_id"]
    again, new = run(s.pets.Grant(G, 5, "HAMSTER", "test", CONFIG))
    assert not new and again["xp"] == 0 and run(s.pets.Cards(G, 5)) == {"HAMSTER": 1}
    other, _ = run(s.pets.Grant(G, 5, "PARROT", "test", CONFIG))
    assert run(s.pets.ActiveId(G, 5)) == pet["pet_id"]  # still the first one
    assert len(run(s.pets.List(G, 5))) == 2
    with pytest.raises(PetError):
        run(s.pets.Grant(G, 5, "NOPE", "test", CONFIG))


def test_concurrent_grants_dont_duplicate():
    s = services()

    async def many():
        return await asyncio.gather(*(s.pets.Grant(G, 5, "HAMSTER", "t", CONFIG) for _ in range(5)))

    results = run(many())
    assert sum(new for _, new in results) == 1
    assert len(run(s.pets.List(G, 5))) == 1


def test_feeding_costs_credits_gives_xp_and_respects_cooldown():
    s = services()
    run(s.economy.Add(G, 5, 1000, "seed"))
    pet, _ = run(s.pets.Grant(G, 5, "HAMSTER", "t", CONFIG))
    with pytest.raises(PetError):
        run(s.pets.Care(G, 5, "food", CONFIG))  # full: nothing charged
    assert run(s.economy.Balance(G, 5)) == 1000
    s.pets.pets.c.update_one({"pet_id": pet["pet_id"]}, {"$set": {"hunger": 20}})
    view, old, new = run(s.pets.Care(G, 5, "food", CONFIG))
    assert view.hunger == pytest.approx(20 + P["food_amount"], abs=0.1)
    assert view.pet["xp"] == view.gained == math.ceil(XpToNext(1, CONFIG) * P["xp_care_percent"])
    assert run(s.economy.Balance(G, 5)) == 1000 - P["food_price"]
    with pytest.raises(PetError):
        run(s.pets.Care(G, 5, "food", CONFIG))  # cooldown
    assert run(s.economy.Balance(G, 5)) == 1000 - P["food_price"]
    entry = s.economy.ledger.c.find_one({"reason": "Comida para mascota"})
    assert entry["kind"] == "destroyed"  # care is a credit sink


def test_care_without_money():
    s = services()
    pet, _ = run(s.pets.Grant(G, 5, "HAMSTER", "t", CONFIG))
    s.pets.pets.c.update_one({"pet_id": pet["pet_id"]}, {"$set": {"happiness": 10}})
    with pytest.raises(InsufficientFunds):
        run(s.pets.Care(G, 5, "play", CONFIG))
    assert s.pets.pets.c.find_one({"pet_id": pet["pet_id"]})["happiness"] == 10


def test_care_double_click_charges_once():
    s = services()
    run(s.economy.Add(G, 5, 1000, "seed"))
    pet, _ = run(s.pets.Grant(G, 5, "HAMSTER", "t", CONFIG))
    s.pets.pets.c.update_one({"pet_id": pet["pet_id"]}, {"$set": {"hunger": 10}})

    async def spam():
        return await asyncio.gather(*(s.pets.Care(G, 5, "food", CONFIG) for _ in range(5)), return_exceptions=True)

    results = run(spam())
    assert sum(not isinstance(r, Exception) for r in results) == 1
    assert run(s.economy.Balance(G, 5)) == 1000 - P["food_price"]


def test_perk_feeds_bonuses_and_global_cap():
    s = services()
    run(s.pets.Grant(G, 5, "DRAGON", "t", CONFIG))
    perk = run(s.pets.Perk(G, 5, "work", CONFIG))
    assert perk == pytest.approx(0.12)
    assert run(s.pets.Perk(G, 5, "chat", CONFIG)) == 0  # wrong archetype
    assert run(s.bonuses.Total(G, 5, "work", CONFIG)) == pytest.approx(0.12)
    run(s.bonuses.Add(G, 5, "work", 0.95, 3600, "test"))
    assert run(s.bonuses.Total(G, 5, "work", CONFIG)) == CONFIG["bonuses"]["max"]


def test_neglected_pet_gives_no_perk():
    s = services()
    pet, _ = run(s.pets.Grant(G, 5, "DRAGON", "t", CONFIG))
    s.pets.pets.c.update_one({"pet_id": pet["pet_id"]}, {"$set": {"care_at": datetime.now(timezone.utc) - timedelta(days=5)}})
    assert run(s.pets.Perk(G, 5, "work", CONFIG)) == 0


def test_saver_discounts_shop_and_fees():
    from core.economy.tax import TransferFee
    from tests.economy.test_shop import member

    s = services()
    run(s.economy.Add(G, 5, 1000, "seed"))
    run(s.pets.Grant(G, 5, "TURTLE", "t", CONFIG))
    discount = run(s.pets.Perk(G, 5, "discount", CONFIG))
    assert discount == pytest.approx(0.12 * 0.6)
    item = run(s.shop.Create(G, {"name": "X", "price": 1000, "type": "collectible", "stock": None, "per_user_limit": None}))
    run(s.economy.Add(G, 5, 1000, "seed"))
    _, total, _ = run(s.shop.Buy(member(5), item["item_id"], 1, CONFIG))
    assert total == round(1000 * (1 - discount))
    assert TransferFee(1000, CONFIG, discount) < TransferFee(1000, CONFIG)


def test_switch_rename_and_evolve():
    s = services()
    run(s.economy.Add(G, 5, 10_000, "seed"))
    pet, _ = run(s.pets.Grant(G, 5, "HAMSTER", "t", CONFIG))
    renamed = run(s.pets.Rename(G, 5, "  @Pelusa   la grande `x` "))
    assert renamed["nickname"] == "Pelusa la grande x"
    with pytest.raises(PetError):
        run(s.pets.Evolve(G, 5, CONFIG))  # level too low
    run(s.pets.GainXp(pet, 10**6, CONFIG))
    old, new = run(s.pets.Evolve(G, 5, CONFIG))
    assert (old["species_id"], new["species_id"]) == ("HAMSTER", "BEAVER")
    assert run(s.economy.Balance(G, 5)) == 10_000 - P["evolve_price"]
    assert run(s.pets.Active(G, 5))["species_id"] == "BEAVER"
    # Can't evolve into a species you already own.
    run(s.pets.Grant(G, 5, "OX", "t", CONFIG))
    with pytest.raises(PetError):
        run(s.pets.Evolve(G, 5, CONFIG))
    with pytest.raises(PetError):
        run(s.pets.SetActive(G, 6, pet["pet_id"]))  # not theirs


def test_delete_species_in_use_is_blocked():
    s = services()
    run(s.pets.Grant(G, 5, "HAMSTER", "t", CONFIG))
    with pytest.raises(PetError):
        run(s.pets.DeleteSpecies(G, "HAMSTER"))
    run(s.pets.DeleteSpecies(G, "BEAVER"))
    assert run(s.pets.GetSpecies(G, "HAMSTER"))["evolves_to"] is None


def test_species_limit_is_per_rarity():
    from core.economy.constants import MAX_SPECIES_PER_RARITY
    from core.economy.pets import PetError

    s = services()
    have = sum(1 for x in run(s.pets.AllSpecies(G)) if x["rarity"] == "epic")
    for i in range(MAX_SPECIES_PER_RARITY - have):
        run(s.pets.CreateSpecies(G, {"name": f"E{i}", "emoji": "🐾", "rarity": "epic", "archetype": "farmer", "description": ""}))
    with pytest.raises(PetError):
        run(s.pets.CreateSpecies(G, {"name": "X", "emoji": "🐾", "rarity": "epic", "archetype": "farmer", "description": ""}))
    run(s.pets.CreateSpecies(G, {"name": "R", "emoji": "🐾", "rarity": "rare", "archetype": "farmer", "description": ""}))  # other rarities still fit
    with pytest.raises(PetError):
        run(s.pets.UpdateSpecies(G, "HAMSTER", {"rarity": "epic"}))


def test_exclusive_species_never_evolve():
    s = services()
    pet, _ = run(s.pets.Grant(G, 9, "PUMPKIN", "test", CONFIG))
    run(s.pets.pets.update_one({"_id": pet["_id"]}, {"$set": {"xp": 10**7}}))
    run(s.pets.UpdateSpecies(G, "PUMPKIN", {"evolves_to": "DRAGON", "evolve_level": 1}))  # even if someone sets it
    with pytest.raises(PetError):
        run(s.pets.Evolve(G, 9, CONFIG))


def test_bundled_art_is_used():
    from core.economy.cards import Art, Icon

    assert Art("pumpkin") is not None and Art("../secret") is None and Art("missing") is None
    a = Icon("🎃", "Calabaza", "legendary", 100, art="pumpkin")
    b = Icon("🎃", "Calabaza", "legendary", 100)
    assert a.tobytes() != b.tobytes()


def test_care_xp_is_a_share_of_the_level():
    from core.economy.pets import CareXp

    pct = P["xp_care_percent"]
    assert CareXp(0, CONFIG) == math.ceil(XpToNext(1, CONFIG) * pct)
    high = sum(XpToNext(l, CONFIG) for l in range(1, 29))  # start of level 29
    assert CareXp(high, CONFIG) == math.ceil(XpToNext(29, CONFIG) * pct)
    top = sum(XpToNext(l, CONFIG) for l in range(1, P["max_level"]))
    assert CareXp(top, CONFIG) == 0


def test_rentista_income():
    from datetime import timedelta

    from core.economy.pets import IncomePerDay, PerkText, PerkValue

    s = services()
    pet, _ = run(s.pets.Grant(G, 11, "SHIBA", "test", CONFIG))
    shiba = run(s.pets.GetSpecies(G, "SHIBA"))
    assert shiba["archetype"] == "earner" and shiba["exclusive"] and shiba["art"] == "shiba"
    per_day = IncomePerDay(PerkValue(shiba, 1), CONFIG)
    assert per_day == round(0.08 * P["income_base"])  # epic level 1 = +8% -> 8% of the base
    assert PerkText("earner", PerkValue(shiba, 1), CONFIG).startswith(f"{per_day} ")
    with pytest.raises(PetError):  # nothing yet
        run(s.pets.Collect(G, 11, CONFIG))
    start = datetime.now(timezone.utc) - timedelta(hours=12)
    run(s.pets.pets.update_one({"_id": pet["_id"]}, {"$set": {"income_at": start, "care_at": datetime.now(timezone.utc)}}))
    amount, hours, _ = run(s.pets.Collect(G, 11, CONFIG))
    assert abs(hours - 12) < 0.01 and abs(amount - per_day / 2) <= 1
    assert run(s.economy.PeekBalance(G, 11)) == amount
    with pytest.raises(PetError):  # just collected
        run(s.pets.Collect(G, 11, CONFIG))
    # Capped at income_max_hours, and the booster multiplier applies.
    run(s.pets.pets.update_one({"_id": pet["_id"]}, {"$set": {"income_at": start - timedelta(days=5)}}))
    amount, hours, _ = run(s.pets.Collect(G, 11, CONFIG, multiplier=1.3))
    assert hours == P["income_max_hours"] and abs(amount - per_day * 1.3) <= 1


def test_switching_pets_restarts_income_and_others_cant_collect():
    from datetime import timedelta

    s = services()
    shiba, _ = run(s.pets.Grant(G, 12, "SHIBA", "test", CONFIG))
    other, _ = run(s.pets.Grant(G, 12, "HAMSTER", "test", CONFIG))
    run(s.pets.pets.update_one({"_id": shiba["_id"]}, {"$set": {"income_at": datetime.now(timezone.utc) - timedelta(hours=20)}}))
    run(s.pets.SetActive(G, 12, other["pet_id"]))
    with pytest.raises(PetError):  # a hamster isn't a Rentista
        run(s.pets.Collect(G, 12, CONFIG))
    run(s.pets.SetActive(G, 12, shiba["pet_id"]))
    with pytest.raises(PetError):  # the timer started again when it became active
        run(s.pets.Collect(G, 12, CONFIG))


def test_reset_user_wipes_everything_but_code_uses_and_boost_flag():
    from core.economy.constants import CODE_USES, INVENTORY, PETS, USERS
    from core.economy.reset import ResetUser

    s = services()
    eco = s.economy
    run(eco.Add(G, 20, 50_000, "admin error"))
    run(eco.users.update_one({"guild_id": G, "user_id": 20}, {"$set": {"bank": 1_000, "boost_rewarded": 123}}))
    run(s.pets.Grant(G, 20, "HAMSTER", "test", CONFIG))
    run(eco.db[INVENTORY].insert_one({"guild_id": G, "user_id": 20, "item_id": "x", "quantity": 2}))
    run(eco.db[CODE_USES].insert_one({"guild_id": G, "user_id": 20, "code": "HALLOWEEN2026"}))
    done = run(ResetUser(eco, G, 20, 1, "test"))
    assert done["wallet"] == 50_000 and done["bank"] == 1_000 and done["mascotas"] == 1 and done["items"] == 1
    assert run(eco.PeekBalance(G, 20)) == 0
    assert run(eco.db[PETS].count_documents({"guild_id": G, "user_id": 20})) == 0
    assert run(eco.db[CODE_USES].count_documents({"user_id": 20})) == 1  # can't redeem again
    assert run(eco.db[USERS].find_one({"guild_id": G, "user_id": 20}))["boost_rewarded"] == 123
    last = run(eco.ledger.find({"user_id": 20}).sort("ts", -1).to_list(length=1))[0]
    assert last["kind"] == "destroyed" and last["amount"] == -50_000 and last["bank"] == -1_000


def test_every_starter_has_a_drawing_and_old_species_get_it():
    import os

    from core.economy.cards import ART_DIR
    from core.economy.pet_catalog import STARTER_SPECIES, StarterDocs

    for Row in STARTER_SPECIES:
        assert os.path.exists(os.path.join(ART_DIR, f"{Row[0]}.png")), Row[0]
    s = Build(EconomyService(DB()))
    old = [{**D, "art": None} for D in StarterDocs(G)]
    run(s.pets.species.insert_many(old))
    run(s.pets.Setup())
    assert run(s.pets.species.find_one({"guild_id": G, "species_id": "HAMSTER"}))["art"] == "hamster"


# ---- selling and repeated cards ----

def test_selling_a_pet_pays_its_rarity_and_level_but_not_the_active_or_last():
    s = services()
    first, _ = run(s.pets.Grant(G, 7, "DRAGON", "test", CONFIG))
    other, _ = run(s.pets.Grant(G, 7, "HAMSTER", "test", CONFIG))
    with pytest.raises(PetError, match="activa"):
        run(s.pets.Sell(G, 7, first["pet_id"], CONFIG))
    run(s.pets.SetActive(G, 7, other["pet_id"]))
    Before = run(s.economy.Balance(G, 7))
    species, paid = run(s.pets.Sell(G, 7, first["pet_id"], CONFIG))
    assert species["species_id"] == "DRAGON" and paid == P["sell_legendary"]
    assert run(s.economy.Balance(G, 7)) == Before + paid
    with pytest.raises(PetError, match="única"):
        run(s.pets.Sell(G, 7, other["pet_id"], CONFIG))
    with pytest.raises(PetError):
        run(s.pets.Sell(G, 7, "nope", CONFIG))


def test_sell_price_grows_two_percent_a_level():
    s = services()
    dragon = run(s.pets.GetSpecies(G, "DRAGON"))
    assert run(s.pets.SellPrice(G, dragon, 1, CONFIG)) == 4000
    assert run(s.pets.SellPrice(G, dragon, 30, CONFIG)) == 6320
    assert run(s.pets.CardPrice(G, dragon, CONFIG)) == 1600


def test_cards_go_to_the_pet_or_get_sold():
    s = services()
    run(s.pets.Grant(G, 8, "PARROT", "test", CONFIG))
    for _ in range(3):
        run(s.pets.Grant(G, 8, "PARROT", "test", CONFIG))
    assert run(s.pets.Cards(G, 8)) == {"PARROT": 3}
    view, _, _, gained = run(s.pets.UseCards(G, 8, "PARROT", 2, CONFIG))
    assert gained == 2 * P["xp_duplicate"] and view.pet["xp"] == gained
    with pytest.raises(PetError, match="tantas"):
        run(s.pets.UseCards(G, 8, "PARROT", 2, CONFIG))
    Before = run(s.economy.Balance(G, 8))
    paid = run(s.pets.SellCards(G, 8, "PARROT", 1, CONFIG))
    assert paid == round(P["sell_common"] * P["card_percent"]) and run(s.economy.Balance(G, 8)) == Before + paid
    assert run(s.pets.Cards(G, 8)) == {}
    with pytest.raises(PetError):
        run(s.pets.SellCards(G, 8, "PARROT", 1, CONFIG))


def test_cards_without_the_pet_can_only_be_sold():
    s = services()
    run(s.pets.Grant(G, 9, "HAMSTER", "test", CONFIG))
    run(s.pets.users.update_one({"guild_id": G, "user_id": 9}, {"$inc": {"pet_cards.OWL": 2}}))
    with pytest.raises(PetError, match="No tienes esa mascota"):
        run(s.pets.UseCards(G, 9, "OWL", 1, CONFIG))
    assert run(s.pets.SellCards(G, 9, "OWL", 2, CONFIG)) == 2 * round(P["sell_epic"] * P["card_percent"])


def test_caring_for_a_pet_that_isnt_active():
    s = services()
    first, _ = run(s.pets.Grant(G, 10, "HAMSTER", "test", CONFIG))
    other, _ = run(s.pets.Grant(G, 10, "PARROT", "test", CONFIG))
    run(s.economy.Add(G, 10, 1000, "test"))
    run(s.pets.pets.update_one({"pet_id": other["pet_id"]}, {"$set": {"hunger": 10.0}}))
    view, _, _ = run(s.pets.Care(G, 10, "food", CONFIG, pet_id=other["pet_id"]))
    assert view.pet["pet_id"] == other["pet_id"] and view.hunger > 10
    assert run(s.pets.ActiveId(G, 10)) == first["pet_id"]
    with pytest.raises(PetError, match="no es tuya"):
        run(s.pets.Care(G, 10, "play", CONFIG, pet_id="nope"))
