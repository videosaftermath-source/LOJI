"""
Website sessions. The browser keeps a random token in an HttpOnly cookie; Mongo keeps only its SHA-256,
so a leaked database can't be used to log in. Mongo deletes expired sessions by itself (TTL index).
"""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

SESSIONS = "web_sessions"


def Now() -> datetime:
    return datetime.now(timezone.utc)


def Hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def Aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class Sessions:
    def __init__(self, db, days: int = 7):
        self.c = db[SESSIONS]
        self.days = days

    async def Setup(self):
        await self.c.create_index("expires_at", expireAfterSeconds=0)
        await self.c.create_index("user_id")

    async def Create(self, user_id: int, username: str) -> str:
        Token = secrets.token_urlsafe(32)
        await self.c.insert_one(
            {
                "_id": Hash(Token),
                "user_id": user_id,
                "username": username,
                "created_at": Now(),
                "expires_at": Now() + timedelta(days=self.days),
            }
        )
        return Token

    async def Get(self, token: str | None) -> dict | None:
        if not token or len(token) > 200:
            return None
        Doc = await self.c.find_one({"_id": Hash(token)})
        if not Doc or Aware(Doc["expires_at"]) <= Now():
            return None
        return Doc

    async def Delete(self, token: str | None):
        if token:
            await self.c.delete_one({"_id": Hash(token)})

    async def DeleteUser(self, user_id: int):
        await self.c.delete_many({"user_id": user_id})
