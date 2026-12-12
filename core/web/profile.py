"""What the website shows about a member: the same data as /perfil, as JSON."""

from core import levels as L
from core.economy.constants import USERS

CARDS = "profile_cards"  # same collection as cogs/Modules/Growth/cards.py


def Key(guild_id: int, user_id: int) -> str:
    return f"{guild_id}:{user_id}"


def Avatar(member) -> str | None:
    try:
        return str(member.display_avatar.replace(size=128).url)
    except Exception:
        return None


def RoleInfo(role) -> dict | None:
    if not role:
        return None
    Color = role.colour.value if getattr(role, "colour", None) else 0
    return {"id": str(role.id), "name": role.name, "color": f"#{Color:06x}" if Color else None}


def Access(member, config: dict | None) -> dict:
    """Staff/admin with the bot's own rules (the roles chosen in /config), so the website never disagrees with it."""
    from core.bot.permissions import RequireAdmin, RequireStaff

    if not config or not config.get("Permissions"):
        Admin = bool(member.guild_permissions.administrator)
        return {"staff": Admin, "admin": Admin}
    Admin = RequireAdmin(config, member)
    return {"staff": Admin or RequireStaff(config, member), "admin": Admin}


async def Currency_(db, guild_id: int) -> dict:
    from core.economy.config import Merge
    from core.economy.constants import CONFIG, DEFAULT_CONFIG

    Saved = await db[CONFIG].find_one({"_id": guild_id}, {"currency": 1}) or {}
    Saved.pop("_id", None)
    return Merge(DEFAULT_CONFIG, Saved)["currency"]


def Hex(color) -> str | None:
    if isinstance(color, (tuple, list)):
        return "#%02x%02x%02x" % tuple(color[:3])
    return color


def BannerVersion(card: dict) -> str:
    """Changes whenever the member picks another banner or uploads a new one, so browsers fetch it again."""
    import hashlib

    Custom = card.get("custom")
    Parts = [str(card.get("banner")), str(card.get("preset")), hashlib.sha1(bytes(Custom)).hexdigest() if Custom else ""]
    return hashlib.sha1("|".join(Parts).encode()).hexdigest()[:10]


async def Build(db, guild, member, config: dict | None, settings: dict, badges=None) -> dict:
    """settings: the guild's levels settings (core.community Store()["levels"])."""
    G = guild.id
    Doc = await db[L.LEVELS].find_one({"_id": Key(G, member.id)}) or {}
    Points = int(Doc.get("xp") or 0)
    PointsRank = await db[L.LEVELS].count_documents({"guild_id": G, "xp": {"$gt": Points}}) + 1 if Points else None
    Got = L.Reached(Points, settings)
    Current = guild.get_role(Got[-1]) if Got else None
    Next = L.NextReward(Points, settings)
    NextRole = guild.get_role(Next["role"]) if Next else None
    From = next((int(X["xp"]) for X in L.Rewards(settings) if Current and X["role"] == Current.id), 0)
    Account = await db[USERS].find_one({"guild_id": G, "user_id": member.id}, {"balance": 1}) or {}
    Balance = int(Account.get("balance") or 0)
    CoinsRank = await db[USERS].count_documents({"guild_id": G, "balance": {"$gt": Balance}}) + 1 if Balance > 0 else None
    Card = await db[CARDS].find_one({"_id": Key(G, member.id)}, {"pending": 0}) or {}
    Currency = await Currency_(db, G)
    from core import profile_extras as PX

    Chosen = PX.CardColor(Card)
    return {
        "id": str(member.id),
        "name": member.display_name,
        "avatar": Avatar(member),
        "bio": Card.get("bio"),
        "color": PX.Hex(Chosen) if Chosen is not None else (RoleInfo(Current) or {}).get("color"),  # embed and accent
        "karma": int(Card.get("karma") or 0),
        "banner": f"/api/members/{member.id}/banner?v={BannerVersion(Card)}",
        "badges": [{"name": B["name"], "color": Hex(B.get("color"))} for B in (await badges(member) if badges else [])],
        "joined": member.joined_at.isoformat() if getattr(member, "joined_at", None) else None,
        "access": Access(member, config),
        "coins": {"balance": Balance, "rank": CoinsRank, "currency": Currency},
        "points": {
            "total": Points,
            "rank": PointsRank,
            "role": RoleInfo(Current),
            "next": {"role": RoleInfo(NextRole), "from": From, "at": int(Next["xp"])} if NextRole else None,
        },
    }


async def Leaderboard(db, guild, kind: str, page: int, size: int = 10) -> dict:
    G = guild.id
    Skip = (page - 1) * size
    if kind == "points":
        Query, Field, Coll = {"guild_id": G, "xp": {"$gt": 0}}, "xp", L.LEVELS
    else:
        Query, Field, Coll = {"guild_id": G, "balance": {"$gt": 0}}, "balance", USERS
    Docs = await db[Coll].find(Query).sort([(Field, -1), ("user_id", 1)]).skip(Skip).limit(size).to_list(length=size)
    Total = await db[Coll].count_documents(Query)
    Rows = []
    for I, D in enumerate(Docs):
        Uid = int(D.get("user_id") or str(D.get("_id", "0:0")).split(":")[-1])
        M = guild.get_member(Uid)
        Rows.append(
            {
                "position": Skip + I + 1,
                "id": str(Uid),
                "name": M.display_name if M else "Usuario que se fue",
                "avatar": Avatar(M) if M else None,
                "value": int(D.get(Field) or 0),
            }
        )
    return {"kind": kind, "page": page, "pages": max(1, -(-Total // size)), "rows": Rows}
