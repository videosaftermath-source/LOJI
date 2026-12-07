"""
Jade: the currency bought with real money. It only buys things in the city (houses, furniture, clothes), at the same
price as coins (1 jade = 1 coin).

It is kept apart from the coins on purpose, so no money bought with real money can reach the casino or the gacha:
- its own wallet (collection jade_wallets) and its own ledger (jade_ledger);
- it can't be sent to anyone, turned into coins or bet;
- the economy reset (core/economy/reset.py) doesn't touch it, because it was paid for.
"""

from datetime import datetime, timezone

from pymongo import ReturnDocument

from core.economy.service import InsufficientFunds, InvalidAmount

WALLETS, LEDGER = "jade_wallets", "jade_ledger"
NAME, EMOJI = "Jade", "💎"


def Now() -> datetime:
    return datetime.now(timezone.utc)


def Format(amount: int) -> str:
    return f"{EMOJI} {int(amount):,} {NAME}".replace(",", ".")


class NotEnoughJade(InsufficientFunds):
    def __init__(self, balance: int):
        super().__init__(balance)
        self.args = (f"No tienes suficiente {NAME}.",)


class JadeService:
    def __init__(self, db):
        self.db = db
        self.wallets = db[WALLETS]
        self.ledger = db[LEDGER]

    async def Setup(self):
        await self.ledger.create_index([("guild_id", 1), ("user_id", 1), ("ts", -1)])

    async def Balance(self, guild_id: int, user_id: int) -> int:
        Doc = await self.wallets.find_one({"_id": f"{guild_id}:{user_id}"}, {"jade": 1})
        return int((Doc or {}).get("jade", 0))

    async def Change(self, guild_id: int, user_id: int, amount: int, reason: str, *, kind: str, ref=None) -> int:
        """Adds `amount` (negative to spend) in one atomic update and logs it. Returns the new balance."""
        if not isinstance(amount, int) or isinstance(amount, bool) or amount == 0:
            raise InvalidAmount("La cantidad tiene que ser un número entero.")
        Key = f"{guild_id}:{user_id}"
        if amount > 0:
            Doc = await self.wallets.find_one_and_update(
                {"_id": Key}, {"$inc": {"jade": amount}, "$setOnInsert": {"guild_id": guild_id, "user_id": user_id}},
                upsert=True, return_document=ReturnDocument.AFTER)
        else:
            Doc = await self.wallets.find_one_and_update(
                {"_id": Key, "jade": {"$gte": -amount}}, {"$inc": {"jade": amount}}, return_document=ReturnDocument.AFTER)
            if Doc is None:
                raise NotEnoughJade(await self.Balance(guild_id, user_id))
        await self.ledger.insert_one({"guild_id": guild_id, "user_id": user_id, "amount": amount, "reason": reason,
                                      "kind": kind, "balance_after": int(Doc["jade"]), "ref": ref, "ts": Now()})
        return int(Doc["jade"])

    async def Add(self, guild_id: int, user_id: int, amount: int, reason: str, kind: str = "created", ref=None) -> int:
        if amount <= 0:
            raise InvalidAmount("La cantidad tiene que ser mayor que 0.")
        return await self.Change(guild_id, user_id, amount, reason, kind=kind, ref=ref)

    async def Remove(self, guild_id: int, user_id: int, amount: int, reason: str, kind: str = "spent", ref=None) -> int:
        if amount <= 0:
            raise InvalidAmount("La cantidad tiene que ser mayor que 0.")
        return await self.Change(guild_id, user_id, -amount, reason, kind=kind, ref=ref)


def For(economy) -> JadeService:
    """The jade wallet that goes with an economy service (same database)."""
    if getattr(economy, "_jade", None) is None:
        economy._jade = JadeService(economy.db)
    return economy._jade


# ---------------- paying in the city ----------------
CURRENCIES = ("monedas", "jade")


def Currency(body: dict | None) -> str:
    """What the member chose to pay with: {"pay": "jade"} or coins (the default)."""
    Pay = str((body or {}).get("pay") or "monedas").lower()
    return "jade" if Pay == "jade" else "monedas"


async def Wallets(economy, guild_id: int, user_id: int) -> dict:
    """{balance, jade} of a member, for the website."""
    return {"balance": await economy.Balance(guild_id, user_id), "jade": await For(economy).Balance(guild_id, user_id)}


async def Charge(economy, currency: str, guild_id: int, user_id: int, price: int, reason: str, ref=None) -> dict:
    """Takes `price` in coins or jade. Raises InsufficientFunds (or NotEnoughJade). Returns both balances after it.
    The caller holds economy.Lock for the member."""
    if price:
        if currency == "jade":
            await For(economy).Remove(guild_id, user_id, price, reason, ref=ref)
        else:
            await economy.Remove(guild_id, user_id, price, reason, ref=ref)
    return await Wallets(economy, guild_id, user_id)


async def Give(economy, currency: str, guild_id: int, user_id: int, amount: int, reason: str, ref=None) -> dict:
    """Gives `amount` back in the currency it was paid with (refunds). Returns both balances after it."""
    if amount:
        if currency == "jade":
            await For(economy).Add(guild_id, user_id, amount, reason, kind="refund", ref=ref)
        else:
            await economy.Add(guild_id, user_id, amount, reason, ref=ref)
    return await Wallets(economy, guild_id, user_id)


def Short(price: int, e: InsufficientFunds, currency: str) -> str:
    Have = f"{e.balance:,}".replace(",", ".")
    Cost = f"{price:,}".replace(",", ".")
    if currency == "jade":
        return f"No te alcanza el {NAME}: cuesta {EMOJI} {Cost} y tienes {EMOJI} {Have}."
    return f"No te alcanza: cuesta {Cost} y tienes {Have}."
