"""
Someone's city avatar with the pet that goes with them, as one picture: for their /perfil card (core/rank_card.py).
The website draws the same on the profile page. The member can hide it from the website (Wardrobe.SetShown).
"""
import json
import os

from PIL import Image

from core.city import avatar as AV
from core.city import companions as CP
from core.city.wardrobe import AVATARS

PETS = os.path.join(os.path.dirname(__file__), "..", "..", "web", "public", "pets")
_pets = {}


def PetSprite(pet: str) -> Image.Image | None:
    """The big drawing of a pet, standing (web/public/pets, made by tools/companions.py)."""
    if "atlas" not in _pets:
        try:
            with open(os.path.join(PETS, "atlas.json")) as f:
                _pets["atlas"] = json.load(f)["pets"]
            _pets["sheet"] = Image.open(os.path.join(PETS, "sheet.png")).convert("RGBA")
        except Exception:
            _pets["atlas"], _pets["sheet"] = {}, None
    P = _pets["atlas"].get(pet)
    if not P or _pets["sheet"] is None:
        return None
    X, Y, W, H = P["big"]["idle"][0]
    return _pets["sheet"].crop((X, Y, X + W, Y + H))


def Draw(look: dict, pet: str | None, scale: int = 5) -> Image.Image:
    """The avatar (feet at the bottom) and, at its right, its pet looking at it. Transparent background."""
    Body = AV.Draw(look)
    Box = Body.getbbox() or (0, 0, *Body.size)
    Body = Body.crop((Box[0], Box[1], Box[2], Box[3]))
    Body = Body.resize((Body.width * scale, Body.height * scale), Image.NEAREST)
    Pet = PetSprite(pet) if pet else None
    if Pet:
        K = max(2, min(round(scale * 0.8), int(Body.height * 0.42 / Pet.height), int(Body.width * 1.3 / Pet.width)))
        Pet = Pet.resize((Pet.width * K, Pet.height * K), Image.NEAREST).transpose(Image.FLIP_LEFT_RIGHT)  # faces its owner
    Gap = scale * 2
    W = Body.width + ((Gap + Pet.width) if Pet else 0)
    H = max(Body.height, Pet.height if Pet else 0)
    Out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    Out.alpha_composite(Body, (0, H - Body.height))
    if Pet:
        Out.alpha_composite(Pet, (Body.width + Gap, H - Pet.height))
    return Out


async def Load(db, member, sections: dict) -> Image.Image | None:
    """The picture for someone's /perfil, or None (no avatar yet, or they hid it on the website)."""
    from core.city.service import Who
    from core.city.wardrobe import Wardrobe

    Key = f"{member.guild.id}:{member.id}"
    Doc = await db[AVATARS].find_one({"_id": Key})
    if not Doc or Doc.get("profile") is False:
        return None
    S = Who(member, sections)
    Booster, Vip = bool(S["booster"]), bool(S["vip"])
    Look = Doc["look"] if Booster else Wardrobe.Basics(None, Doc)  # the Vibe line is only for boosters
    Pets = await db[CP.COLLECTION].find_one({"_id": Key}) or {}
    Pet = Pets.get("active")
    if Pet not in CP.BY_ID or not CP.Allowed(CP.BY_ID[Pet]["group"], Booster, Vip):
        Pet = None
    return Draw(Look, Pet)
