"""
The website's API. It runs inside the bot (so it shares the economy's locks) and is only reachable through
the Cloudflare Worker, which adds the shared secret to every request.

Routes:
  GET  /api/auth/login      -> sends you to Discord to log in
  GET  /api/auth/callback   -> Discord sends you back here; we open your session
  POST /api/auth/logout
  GET  /api/me              -> your profile (coins, points, rank, staff/admin)
  GET  /api/leaderboard     -> ?kind=coins|points&page=1
"""

import hmac
import logging
import secrets
from typing import Awaitable, Callable

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from core.web import profile as P
from core.web.oauth import OAuthError
from core.web.sessions import Sessions
from core.web.settings import WebSettings

logger = logging.getLogger(__name__)

COOKIE = "loji_session"
STATE = "loji_state"
SECRET_HEADER = "x-loji-secret"


class Backend:
    """What the API needs from the bot. The cog gives the real one; tests give a fake."""

    def __init__(
        self,
        guild: Callable[[], object | None],
        member: Callable[[int], Awaitable[object | None]],
        config: Callable[[], Awaitable[dict | None]],
        levels: Callable[[], Awaitable[dict]],
    ):
        self.guild = guild
        self.member = member
        self.config = config
        self.levels = levels


def CreateApp(settings: WebSettings, db, backend: Backend, oauth, sessions: Sessions | None = None) -> FastAPI:
    app = FastAPI(title="LOJI web", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.sessions = sessions or Sessions(db, settings.session_days)

    def Cookie(response, name: str, value: str, max_age: int):
        response.set_cookie(name, value, max_age=max_age, httponly=True, secure=True, samesite="lax", path="/")

    @app.middleware("http")
    async def OnlyFromWorker(request: Request, call_next):
        Given = request.headers.get(SECRET_HEADER, "")
        if not hmac.compare_digest(Given.encode(), settings.secret.encode()):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        return await call_next(request)

    async def CurrentMember(request: Request):
        Session = await app.state.sessions.Get(request.cookies.get(COOKIE))
        if not Session:
            raise HTTPException(401, "Inicia sesión con Discord")
        Member = await backend.member(Session["user_id"])
        if not Member:
            raise HTTPException(403, "Ya no estás en el servidor")
        return Member

    @app.get("/api/auth/login")
    async def Login():
        State = secrets.token_urlsafe(24)
        R = RedirectResponse(oauth.AuthorizeUrl(State), status_code=302)
        Cookie(R, STATE, State, 600)
        return R

    @app.get("/api/auth/callback")
    async def Callback(request: Request, code: str = "", state: str = "", error: str = ""):
        Expected = request.cookies.get(STATE, "")
        if error or not code or not state or not Expected or not hmac.compare_digest(state, Expected):
            return RedirectResponse("/?error=login", status_code=302)
        try:
            User = await oauth.Identify(code)
        except (OAuthError, KeyError) as e:
            logger.warning(f"[Web] Login failed: {e}")
            return RedirectResponse("/?error=login", status_code=302)
        except Exception:
            logger.exception("[Web] Login failed")
            return RedirectResponse("/?error=login", status_code=302)
        UserId = int(User["id"])
        if not await backend.member(UserId):
            return RedirectResponse("/?error=not_member", status_code=302)
        Token = await app.state.sessions.Create(UserId, User.get("username", ""))
        R = RedirectResponse("/", status_code=302)
        Cookie(R, COOKIE, Token, settings.session_days * 86400)
        R.delete_cookie(STATE, path="/")
        return R

    @app.post("/api/auth/logout")
    async def Logout(request: Request):
        await app.state.sessions.Delete(request.cookies.get(COOKIE))
        R = JSONResponse({"ok": True})
        R.delete_cookie(COOKIE, path="/")
        return R

    @app.get("/api/me")
    async def Me(request: Request):
        Member = await CurrentMember(request)
        Guild = backend.guild()
        return await P.Build(db, Guild, Member, await backend.config(), await backend.levels())

    @app.get("/api/leaderboard")
    async def Leaderboard(request: Request, kind: str = "coins", page: int = 1):
        await CurrentMember(request)
        if kind not in ("coins", "points"):
            raise HTTPException(400, "kind debe ser coins o points")
        return await P.Leaderboard(db, backend.guild(), kind, max(1, min(page, 1000)))

    @app.get("/api/health")
    async def Health():
        return {"ok": True, "guild": backend.guild() is not None}

    @app.exception_handler(HTTPException)
    async def Errors(request: Request, exc: HTTPException):
        return JSONResponse({"error": exc.detail}, status_code=exc.status_code)

    return app
