"""Paying in the city: everything is paid with the server's coins."""

from core.economy.service import InsufficientFunds


async def Charge(economy, guild_id: int, user_id: int, price: int, reason: str, ref=None) -> dict:
    """Takes `price` coins. Raises InsufficientFunds. Returns {balance} after it. The caller holds economy.Lock."""
    if price:
        await economy.Remove(guild_id, user_id, price, reason, ref=ref)
    return {"balance": await economy.Balance(guild_id, user_id)}


async def Give(economy, guild_id: int, user_id: int, amount: int, reason: str, ref=None) -> dict:
    """Gives `amount` coins back (refunds). Returns {balance} after it."""
    if amount:
        await economy.Add(guild_id, user_id, amount, reason, ref=ref)
    return {"balance": await economy.Balance(guild_id, user_id)}


def Short(price: int, e: InsufficientFunds) -> str:
    Have = f"{e.balance:,}".replace(",", ".")
    Cost = f"{price:,}".replace(",", ".")
    return f"No te alcanza: cuesta {Cost} y tienes {Have}."
