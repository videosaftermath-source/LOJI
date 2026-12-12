"""
The profile card from the website: the same things /tarjeta does in Discord (cogs/Modules/Growth/cards.py), on the
same documents (collection profile_cards), so a change on either side shows on both.

- bio: the phrase on the card (cleaned like /tarjeta bio: one line, no links or mentions).
- color: the color of their /perfil (the embed's bar and the card's accent); None goes back to their rank role's.
- banner: one of the server's banners, or "custom" (their own one, approved by staff) while they can use it.
- upload: their own banner (the server tag, boosters and VIP): cropped to 1500x600 and sent to staff, who approve or
  reject it in Discord like /tarjeta subir. One waiting at a time; a new upload replaces the one waiting.
"""

import asyncio
from datetime import datetime, timedelta, timezone

from core import rank_card as R
from core.profile_extras import CardColor, Hex, ParseColor, ProfileError
from core.web.profile import CARDS, Key

MAX_UPLOAD = 8 * 1024 * 1024
UPLOAD_GAP = timedelta(minutes=2)  # between uploads, so nobody floods the staff's channel


class CardError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


class WebCard:
    def __init__(self, db, clean_bio, can_custom, submit, who: str = "el tag del servidor, boosters y VIP"):
        self.col = db[CARDS]
        self.clean_bio = clean_bio  # (text) -> str | None
        self.can_custom = can_custom  # (member) -> bool
        self.submit = submit  # async (member, jpeg bytes) -> message for them (posts it in the staff's channel)
        self.who = who

    async def Doc(self, member) -> dict:
        return await self.col.find_one({"_id": Key(member.guild.id, member.id)}) or {}

    async def State(self, member) -> dict:
        Doc = await self.Doc(member)
        Custom = bool(Doc.get("custom"))
        Can = bool(self.can_custom(member))
        Preset = Doc.get("preset") if Doc.get("preset") in R.NAMES else R.DEFAULT_BANNER
        Banner = Doc.get("banner")
        Current = "custom" if Banner == "custom" and Custom and Can else Banner if Banner in R.NAMES else Preset
        return {
            "bio": Doc.get("bio"),
            "bio_max": 120,
            "banner": Current,
            "presets": [{"id": I, "name": N} for I, N in R.BANNER_LIST],
            "can_custom": Can,
            "has_custom": Custom,
            "pending": bool(Doc.get("pending")),
            "color": Hex(CardColor(Doc)),  # None: their rank role's color
            "hide_status": bool(Doc.get("hide_status")),
            "who": self.who,
        }

    async def Set(self, member, body: dict) -> dict:
        Changes = {"guild_id": member.guild.id, "user_id": member.id}
        if "bio" in body:
            if body["bio"] is not None and not isinstance(body["bio"], str):
                raise CardError("La frase tiene que ser texto.")
            Changes["bio"] = self.clean_bio(body["bio"])
        if "banner" in body:
            Value = str(body["banner"] or "")
            if Value in R.NAMES:
                Changes["banner"] = Changes["preset"] = Value
            elif Value == "custom":
                if not self.can_custom(member):
                    raise CardError(f"Tu banner propio es para {self.who}.", 403)
                if not (await self.Doc(member)).get("custom"):
                    raise CardError("Aún no tienes un banner propio aprobado.", 404)
                Changes["banner"] = "custom"
            else:
                raise CardError("Ese fondo no existe.")
        Unset = {}
        if "color" in body:
            try:
                Color = ParseColor(body["color"])
            except ProfileError as e:
                raise CardError(str(e))
            if Color is None:
                Unset["color"] = ""
            else:
                Changes["color"] = Color
        if len(Changes) == 2 and not Unset:
            raise CardError("No hay nada que cambiar.")
        await self.col.update_one({"_id": Key(member.guild.id, member.id)}, {"$set": Changes, **({"$unset": Unset} if Unset else {})}, upsert=True)
        return await self.State(member)

    async def Upload(self, member, data: bytes) -> dict:
        if not self.can_custom(member):
            raise CardError(f"Subir tu propio banner es para {self.who}.", 403)
        if not data or len(data) > MAX_UPLOAD:
            raise CardError("Sube una imagen (PNG, JPG o WEBP) de menos de 8 MB.")
        Doc = await self.Doc(member)
        At = Doc.get("pending_at")
        if At and At.tzinfo is None:
            At = At.replace(tzinfo=timezone.utc)
        if At and datetime.now(timezone.utc) - At < UPLOAD_GAP:
            raise CardError("Acabas de enviar uno: espera un par de minutos antes de subir otro.", 429)
        try:
            Jpeg = await asyncio.to_thread(R.PrepareUpload, data)
        except ValueError as e:
            raise CardError(str(e))
        Note = await self.submit(member, Jpeg)
        return {"note": Note, **await self.State(member)}
