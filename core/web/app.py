"""
The website's API. It runs inside the bot (so it shares the economy's locks) and is only reachable through
the Cloudflare Worker, which adds the shared secret to every request.

Routes:
  GET  /api/auth/login      -> sends you to Discord to log in (old links)
  POST /api/auth/start      -> {url}: where to log in on Discord (the website goes there itself)
  GET  /api/auth/callback   -> (old) Discord sent you back here; we open your session
  POST /api/auth/finish     -> {code, state}: the /entrar page hands over what Discord sent; we open your session
  POST /api/me/tutorial     -> {name: "web" | "ciudad"}: that guide of Xiao Yue has been seen
  POST /api/auth/logout
  GET  /api/me              -> your profile (coins, points, rank, staff/admin)
  GET  /api/members/{id}    -> someone's profile (same data as /api/me, without their access)
  GET  /api/members/{id}/banner -> their card banner (JPEG)
  GET  /api/me/card/preview -> ?bio=&banner=&color=: your /perfil card as Discord shows it, with those changes (WEBP)
  POST /api/me/song         -> {link}: your song on the profile (1000 coins) · {link: null}: take it off
  POST /api/me/where        -> {where}: the page you have open says where you are · {where: null}: you left
  POST /api/me/status       -> {hide}: hide (or show) where you are and when you were last seen
  GET  /api/leaderboard     -> ?kind=coins|points&page=1
  GET  /api/casino          -> games, limits, paytable, your balance and stats, recent rounds
  POST /api/casino/{game}   -> play: slots {amount} · coinflip {amount, side} · roulette {amount, bet} · race {amount, horse}
                               crash/blackjack/mines/hilo: {action: "start", amount, ...} then {action: ...}
  GET  /api/casino/{game}/state -> the game in progress, to pick it up after reloading
  GET  /api/gacha           -> active banners with their prizes, your pity, rates and history
  POST /api/gacha/{banner}  -> pull {count: 1 | 10}
  GET  /api/pets            -> your gacha pets, their care and your repeated cards
  POST /api/pets/{action}   -> food, play, active, rename, evolve, collect, sell, cards-use, cards-sell
  GET  /api/vip             -> the paid tiers, booster and tag perks (from the bot's settings) and which you have
  GET  /api/staff           -> staff panel (read-only): what you may see, stats and the roster
  GET  /api/staff/quota | infractions?scope=&staff= | loa | promotions?staff= | suspensions
  GET  /api/staff/members/{id} -> a staff member's profile, with what your permissions allow
  GET  /api/staff/expedientes -> expedientes (tasks as classified documents), your card level, readable or not,
                                  and the departments a new one can go to (level 3+)
  GET  /api/staff/expedientes/{n}/imagen -> the document (PNG): whole if your card reaches its level, censored if not
  POST /api/staff/expedientes/preview {format, title, text, level, priority, procedure?, note?, assignees?, deadline?, censored?} -> PNG
  POST /api/staff/expedientes {same} -> creates it like /tareas expediente (level 3+)
  POST /api/staff/loa/preview {start?: "YYYY-MM-DD", days, reason} -> what the request would be, and its warnings
  POST /api/staff/loa {..., confirm: true} -> request your LOA (same as /loa request)
  POST /api/staff/loa/cancel -> cancel your pending request
  GET  /api/staff/infractions/options -> types and people you may sanction
  POST /api/staff/infractions/preview {staff, action, reason, notes?, expiration?, anonymous?} -> what would happen
  POST /api/staff/infractions {..., confirm: true, skip_escalation?} -> issue it (same as /infraction issue)
  POST /api/staff/infractions/void {id, confirm: true} -> void it (same as the Void button)
  GET  /api/staff/promotions/options -> ladders and people you may promote
  POST /api/staff/promotions/preview {staff, reason, department?, rank?} -> who goes from what to what
  POST /api/staff/promotions {..., confirm: true} -> promote (same as /promote)
  Admin actions need a login from the last 72 hours; otherwise 403 with "relogin": true.
  GET  /api/fun             -> Entretenimiento (events team and admins): settings, open events, your drafts, history
  POST /api/fun/events      -> save your draft {id?, title, description, start, prizes, signup, slots, native, voice, json, banner?}
  GET  /api/fun/events/{id}/render | banner -> the live preview's components / the draft's banner
  POST /api/fun/events/{id}/preview | publish | discard | finish {winners: [ids]} | cancel
  GET  /api/fun/giveaways | drops, POST .../render | preview | (publish), POST .../{id}/end | reroll | cancel | close
       (core/web/fun_prizes.py)
  GET  /api/fun/anime (| members?q= | schedule.png | {id}/cover.jpg), POST /api/fun/anime {show} | settings | publish,
       POST /api/fun/anime/{id}/remove | aired {key, n} (core/web/fun_anime.py)
"""

import hmac
import logging
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Awaitable, Callable

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response

from core import profile_extras as PX
from core.web import profile as P
from core.web.oauth import OAuthError
from core.web.sessions import Sessions
from core.web.settings import WebSettings

logger = logging.getLogger(__name__)

COOKIE = "loji_session"
FRESH = timedelta(hours=72)  # admin actions need a login this recent
RELOGIN = "Por seguridad, vuelve a iniciar sesión para hacer cambios (cada 72 horas)."
STATE = "loji_state"
TUTORIALS = "web_tutorials"
GUIDES = ("web", "ciudad")  # Xiao Yue's guides: the website and the city
SECRET_HEADER = "x-loji-secret"


FUN_BODY_MAX = 12 * 1024 * 1024  # an 8 MB banner as base64, plus the rest

class Backend:
    """What the API needs from the bot. The cog gives the real one; tests give a fake."""

    def __init__(
        self,
        guild: Callable[[], object | None],
        member: Callable[[int], Awaitable[object | None]],
        config: Callable[[], Awaitable[dict | None]],
        levels: Callable[[], Awaitable[dict]],
        badges: Callable[[object], Awaitable[list[dict]]] | None = None,
        banner: Callable[[object], Awaitable[bytes | None]] | None = None,
        casino=None,
        gacha=None,
        staff=None,
        vip=None,
        city=None,
        plaza=None,
        fishing=None,
        cart=None,
        ramen=None,
        sacks=None,
        tea=None,
        medals=None,
        card=None,
        pets=None,
        preview=None,
        songs=None,
        fun=None,
        xmas=None,
    ):
        self.guild = guild
        self.member = member
        self.config = config
        self.levels = levels
        self.badges = badges  # [{"name", "color"}] like /perfil
        self.medals = medals  # core.web.medals.WebMedals
        self.pets = pets  # core.web.pets.WebPets (the Mascotas tab)
        self.card = card  # core.web.card.WebCard (bio, banner and your own banner, like /tarjeta)
        self.banner = banner  # JPEG of the member's card banner (chosen, own upload, or the default)
        self.casino = casino  # core.web.casino.WebCasino
        self.gacha = gacha  # core.web.gacha.WebGacha
        self.staff = staff  # core.web.staff.WebStaff
        self.vip = vip  # core.web.vip.WebVip
        self.city = city  # core.web.city.WebCity
        self.plaza = plaza  # core.city.chat.PlazaChat (the Plaza's chat, tied to a Discord channel)
        self.fishing = fishing  # core.city.fishing.Fishing (fishing at the ends of the piers)
        self.cart = cart  # core.city.cart.Cart (las vías del Sótano, the mine cart ride)
        self.ramen = ramen  # core.city.ramen.Ramen (el puesto de ramen)
        self.sacks = sacks  # core.city.sacks.Sacks (Atrapabolsas, en la Casa de té)
        self.tea = tea  # core.city.tea.TeaHouse (la Casa de té de Xiao Yue)
        self.preview = preview  # async (member, {bio?, banner?, color?}) -> WEBP of their /perfil card with those changes
        self.songs = songs  # core.profile_extras.Songs (their song on the profile, charged)
        self.fun = fun  # core.web.fun.WebFun (Entretenimiento: /evento from the website)
        self.xmas = xmas  # core.web.xmas.WebXmas (el Arbolito de Navidad)


def CreateApp(settings: WebSettings, db, backend: Backend, oauth, sessions: Sessions | None = None) -> FastAPI:
    app = FastAPI(title="LOJI web", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.sessions = sessions or Sessions(db, settings.session_days)
    seen = PX.SeenFor(db)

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
        try:
            await seen.Touch(Member.guild.id, Member.id, "web")
        except Exception:
            logger.debug("[Web] Could not save last seen", exc_info=True)
        return Member

    # The login's state is signed by us, so it works even if Discord sends you back to another browser (on a phone,
    # the Discord app often opens the link outside the browser that started): no cookie is needed to check it.
    STATE_TTL = 15 * 60

    def NewState() -> str:
        Body_ = f"{int(time.time()):x}.{secrets.token_urlsafe(12)}"
        return f"{Body_}.{hmac.new(settings.secret.encode(), Body_.encode(), 'sha256').hexdigest()[:32]}"

    def GoodState(state: str, cookie: str) -> bool:
        if cookie and hmac.compare_digest(state, cookie):
            return True
        try:
            Ts, Nonce, Sig = state.split(".")
            Age = time.time() - int(Ts, 16)
        except ValueError:
            return False
        Want = hmac.new(settings.secret.encode(), f"{Ts}.{Nonce}".encode(), "sha256").hexdigest()[:32]
        return hmac.compare_digest(Sig, Want) and -60 <= Age <= STATE_TTL

    @app.get("/api/auth/login")
    async def Login():
        State = NewState()
        R = RedirectResponse(oauth.AuthorizeUrl(State), status_code=302)
        Cookie(R, STATE, State, 600)
        return R

    @app.post("/api/auth/start")
    async def Start():
        """The website's login button: it gets Discord's address and the browser goes there straight from the page,
        so no address of ours bounces anyone to a login screen (browsers distrust that on new domains)."""
        State = NewState()
        R = JSONResponse({"url": oauth.AuthorizeUrl(State)})
        Cookie(R, STATE, State, 600)
        return R

    async def Finish_(request: Request, code: str, state: str, error: str) -> tuple[str | None, str | None]:
        """(session token, None) or (None, why: "login" | "not_member")."""
        if error or not code or not state or not GoodState(state, request.cookies.get(STATE, "")):
            logger.info(f"[Web] Login refused: {'Discord said ' + error if error else 'no code' if not code else 'bad state'}")
            return None, "login"
        try:
            User = await oauth.Identify(code)
        except (OAuthError, KeyError) as e:
            logger.warning(f"[Web] Login failed: {e}")
            return None, "login"
        except Exception:
            logger.exception("[Web] Login failed")
            return None, "login"
        UserId = int(User["id"])
        if not await backend.member(UserId):
            return None, "not_member"
        return await app.state.sessions.Create(UserId, User.get("username", "")), None

    @app.get("/api/auth/callback")
    async def Callback(request: Request, code: str = "", state: str = "", error: str = ""):
        Token, Why = await Finish_(request, code, state, error)
        if not Token:
            return RedirectResponse(f"/?error={Why}", status_code=302)
        R = RedirectResponse("/", status_code=302)
        Cookie(R, COOKIE, Token, settings.session_days * 86400)
        R.delete_cookie(STATE, path="/")
        return R

    @app.post("/api/auth/finish")
    async def Finish(request: Request):
        Data = await Body(request)
        Token, Why = await Finish_(request, str(Data.get("code") or ""), str(Data.get("state") or ""), str(Data.get("error") or ""))
        if not Token:
            return JSONResponse({"error": Why}, status_code=400)
        R = JSONResponse({"ok": True})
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
        Data = await P.Build(db, Guild, Member, await backend.config(), await backend.levels(), backend.badges)
        Seen = await db[TUTORIALS].find_one({"_id": f"{Member.guild.id}:{Member.id}"}) or {}
        Data["tutorials"] = sorted(Seen.get("seen") or {})
        Data["access"]["fun"] = (await backend.fun.Access(Member))["any"] if backend.fun else False
        Data["access"]["xmas"] = await backend.xmas.Access() if backend.xmas else False
        return await WithHouse(Data, Member, mine=True)

    @app.post("/api/me/tutorial")
    async def TutorialSeen(request: Request):
        """Xiao Yue's guides: once one is finished (or skipped) it doesn't open by itself again, on any device."""
        Member = await CurrentMember(request)
        Name = str((await Body(request)).get("name") or "")
        if Name not in GUIDES:
            raise HTTPException(400, "Esa guía no existe")
        await db[TUTORIALS].update_one({"_id": f"{Member.guild.id}:{Member.id}"},
                                       {"$set": {f"seen.{Name}": datetime.now(timezone.utc)}}, upsert=True)
        return {"ok": True}

    async def WithHouse(data: dict, member, mine: bool = False) -> dict:
        G = member.guild.id
        try:
            data["records"] = await PX.Records(db, G, member.id)
            data["status"] = await seen.Status(G, member.id, mine)
            data["song"] = await backend.songs.Get(G, member.id) if backend.songs else None
        except Exception:
            logger.exception("[Web] Could not read the profile's extras")
        if backend.city:
            data["house"] = await backend.city.House(member.guild.id, member.id)
            try:
                data["figure"] = await backend.city.Figure(member, mine)  # their city avatar and pet
            except Exception:
                logger.exception("[Web] Could not read the city avatar")
        if backend.medals:
            try:
                data["medals"] = await backend.medals.Page(member)
            except Exception:
                logger.exception("[Web] Could not read the medals")
        return data

    @app.post("/api/me/medals")
    async def FeatureMedals(request: Request):
        """The medals shown first (on /perfil, the profile and the Vitrina de medallas)."""
        Member = await CurrentMember(request)
        if not backend.medals:
            raise HTTPException(503, "Las medallas no están disponibles")
        Ids = (await Body(request)).get("featured")
        if not isinstance(Ids, list):
            raise HTTPException(400, "Elige una lista de medallas")
        try:
            return await backend.medals.Feature(Member, Ids)
        except ValueError as e:
            raise HTTPException(400, str(e))

    def Card():
        if not backend.card:
            raise HTTPException(503, "Editar el perfil no está disponible")
        return backend.card

    async def CardCall(do):
        from core.web.card import CardError

        try:
            return await do
        except CardError as e:
            raise HTTPException(e.status, str(e))

    @app.get("/api/me/card")
    async def MyCard(request: Request):
        """What you can change on your profile: the phrase, the banner, and whether you can upload your own."""
        Member = await CurrentMember(request)
        return await CardCall(Card().State(Member))

    @app.post("/api/me/card")
    async def EditCard(request: Request):
        """{bio?, banner?}: the same as /tarjeta bio and /tarjeta fondo."""
        Member = await CurrentMember(request)
        return await CardCall(Card().Set(Member, await Body(request)))

    @app.post("/api/me/card/upload")
    async def UploadBanner(request: Request):
        """Your own banner (the image itself as the body): staff review it in Discord, like /tarjeta subir."""
        Member = await CurrentMember(request)
        from core.web.card import MAX_UPLOAD

        if int(request.headers.get("content-length") or 0) > MAX_UPLOAD:
            raise HTTPException(413, "La imagen pesa más de 8 MB.")
        Data = b""
        async for Chunk in request.stream():
            Data += Chunk
            if len(Data) > MAX_UPLOAD:
                raise HTTPException(413, "La imagen pesa más de 8 MB.")
        return await CardCall(Card().Upload(Member, Data))

    @app.get("/api/me/card/preview")
    async def CardPreview(request: Request, bio: str | None = None, banner: str | None = None, color: str | None = None):
        """Your /perfil card as Discord shows it, with the changes you're trying (not saved)."""
        Member = await CurrentMember(request)
        if not backend.preview:
            raise HTTPException(503, "La vista previa no está disponible")
        Changes = {}
        if bio is not None:
            Changes["bio"] = (backend.card.clean_bio(bio) if backend.card else bio[:120])
        if banner:
            Changes["banner"] = banner
        if color is not None:
            try:
                Changes["color"] = PX.ParseColor(color)
            except PX.ProfileError as e:
                raise HTTPException(400, str(e))
        Data = await backend.preview(Member, Changes)
        return Response(Data, media_type="image/webp", headers={"cache-control": "no-store"})

    @app.post("/api/me/song")
    async def MySong(request: Request):
        """{link}: put your song (charged, like /tarjeta cancion); {link: null}: take it off (free)."""
        Member = await CurrentMember(request)
        if not backend.songs:
            raise HTTPException(503, "Las canciones no están disponibles")
        Link = (await Body(request)).get("link")
        G = Member.guild.id
        if not Link:
            await backend.songs.Remove(G, Member.id)
            return {"song": None}
        try:
            return await backend.songs.Set(G, Member.id, str(Link))
        except PX.ProfileError as e:
            raise HTTPException(e.status, str(e))

    @app.post("/api/me/where")
    async def MyWhere(request: Request):
        """{where}: the page you have open says where you are (PLACES), every minute or so; {where: null}: you left."""
        Member = await CurrentMember(request)
        Where = (await Body(request)).get("where")
        try:
            await seen.Where(Member.guild.id, Member.id, str(Where) if Where else None)
        except PX.ProfileError as e:
            raise HTTPException(400, str(e))
        return {"ok": True}

    @app.post("/api/me/status")
    async def MyStatus(request: Request):
        """{hide}: whether others see where you are and when you were last seen."""
        Member = await CurrentMember(request)
        Hide = bool((await Body(request)).get("hide"))
        await seen.Hide(Member.guild.id, Member.id, Hide)
        return await seen.Status(Member.guild.id, Member.id, True)

    async def Someone(user_id: str):
        if not user_id.isdigit() or len(user_id) > 20:
            raise HTTPException(404, "No encontrado")
        Member = await backend.member(int(user_id))
        if not Member:
            raise HTTPException(404, "Esa persona no está en el servidor")
        return Member

    @app.get("/api/members/{user_id}")
    async def MemberProfile(request: Request, user_id: str):
        await CurrentMember(request)
        Member = await Someone(user_id)
        Data = await P.Build(db, backend.guild(), Member, await backend.config(), await backend.levels(), backend.badges)
        Data.pop("access", None)
        return await WithHouse(Data, Member)

    @app.get("/api/members/{user_id}/banner")
    async def Banner(request: Request, user_id: str):
        await CurrentMember(request)
        Member = await Someone(user_id)
        Data = await backend.banner(Member) if backend.banner else None
        if not Data:
            raise HTTPException(404, "Sin banner")
        return Response(Data, media_type="image/jpeg", headers={"cache-control": "private, max-age=600"})

    @app.get("/api/leaderboard")
    async def Leaderboard(request: Request, kind: str = "coins", page: int = 1):
        await CurrentMember(request)
        if kind not in ("coins", "points"):
            raise HTTPException(400, "kind debe ser coins o points")
        return await P.Leaderboard(db, backend.guild(), kind, max(1, min(page, 1000)))

    def Casino():
        if not backend.casino:
            raise HTTPException(503, "El casino no está disponible")
        return backend.casino

    @app.get("/api/casino")
    async def CasinoLobby(request: Request):
        Member = await CurrentMember(request)
        return await Casino().Lobby(Member, await backend.config())

    @app.get("/api/casino/{game}/state")
    async def CasinoState(request: Request, game: str):
        from core.web.casino import WebCasinoError

        Member = await CurrentMember(request)
        try:
            return await Casino().State(Member, game)
        except WebCasinoError as e:
            raise HTTPException(e.status, str(e))

    @app.post("/api/casino/{game}")
    async def CasinoPlay(request: Request, game: str):
        from core.web.casino import WebCasinoError

        Member = await CurrentMember(request)
        try:
            Body = await request.json()
        except Exception:
            Body = None
        if not isinstance(Body, dict):
            raise HTTPException(400, "Petición no válida")
        try:
            return await Casino().Play(Member, await backend.config(), game, Body)
        except WebCasinoError as e:
            raise HTTPException(e.status, str(e))

    def Gacha():
        if not backend.gacha:
            raise HTTPException(503, "El gacha no está disponible")
        return backend.gacha

    @app.get("/api/gacha")
    async def GachaLobby(request: Request):
        Member = await CurrentMember(request)
        return await Gacha().Lobby(Member, await backend.config())

    @app.post("/api/gacha/{banner}")
    async def GachaPull(request: Request, banner: str):
        from core.web.gacha import WebGachaError

        Member = await CurrentMember(request)
        try:
            Body = await request.json()
        except Exception:
            Body = None
        if not isinstance(Body, dict):
            raise HTTPException(400, "Petición no válida")
        try:
            return await Gacha().Pull(Member, await backend.config(), banner, Body)
        except WebGachaError as e:
            raise HTTPException(e.status, str(e))

    def Pets():
        if not backend.pets:
            raise HTTPException(503, "Las mascotas no están disponibles")
        return backend.pets

    @app.get("/api/pets")
    async def PetsLobby(request: Request):
        """Your gacha pets, their care, and your repeated cards."""
        Member = await CurrentMember(request)
        return await Pets().Lobby(Member, await backend.config())

    @app.post("/api/pets/{action}")
    async def PetsAct(request: Request, action: str):
        """food, play, active, rename, evolve, collect, sell, cards-use, cards-sell ({pet}, {species, count}...)."""
        from core.web.pets import WebPetsError

        Member = await CurrentMember(request)
        try:
            return await Pets().Act(Member, await backend.config(), action, await Body(request))
        except WebPetsError as e:
            raise HTTPException(e.status, str(e))

    async def Staff(request: Request, call):
        from core.web.staff import StaffError

        Member = await CurrentMember(request)
        if not backend.staff:
            raise HTTPException(503, "El panel de staff no está disponible")
        try:
            return await call(backend.staff, Member)
        except StaffError as e:
            raise HTTPException(e.status, str(e))

    async def Xmas(request: Request, call):
        from core.xmas import XmasError

        Member = await CurrentMember(request)
        if not backend.xmas:
            raise HTTPException(503, "El Arbolito no está disponible")
        try:
            return await call(backend.xmas, Member)
        except XmasError as e:
            raise HTTPException(e.status, str(e))

    @app.get("/api/arbolito")
    async def XmasOverview(request: Request):
        return await Xmas(request, lambda X, M: X.Overview(M))

    @app.get("/api/arbolito/miembros")
    async def XmasMembers(request: Request, q: str = ""):
        return await Xmas(request, lambda X, M: X.Members(M, q))

    @app.get("/api/arbolito/arbol/{user_id}")
    async def XmasTree(request: Request, user_id: str):
        return await Xmas(request, lambda X, M: X.Tree(M, user_id))

    @app.post("/api/arbolito/arbol")
    async def XmasSaveTree(request: Request):
        Data = await Body(request)
        return await Xmas(request, lambda X, M: X.SaveTree(M, Data))

    @app.post("/api/arbolito/regalo")
    async def XmasGive(request: Request):
        Data = await Body(request)
        return await Xmas(request, lambda X, M: X.Give(M, Data))

    @app.post("/api/arbolito/regalo/{gift_id}/{action}")
    async def XmasGiftAction(request: Request, gift_id: str, action: str):
        if action not in ("abrir", "retirar"):
            raise HTTPException(404, "No existe")
        return await Xmas(request, lambda X, M: X.Open(M, gift_id) if action == "abrir" else X.TakeBack(M, gift_id))

    async def Fun(request: Request, call):
        from core.web.fun import FunError

        Member = await CurrentMember(request)
        if not backend.fun:
            raise HTTPException(503, "Entretenimiento no está disponible")
        try:
            return await call(backend.fun, Member)
        except FunError as e:
            raise HTTPException(e.status, str(e))

    @app.get("/api/fun")
    async def FunOverview(request: Request):
        return await Fun(request, lambda F, M: F.Overview(M))

    @app.post("/api/fun/events")
    async def FunSave(request: Request):
        if int(request.headers.get("content-length") or 0) > FUN_BODY_MAX:
            raise HTTPException(413, "El banner pesa demasiado (máximo 8 MB).")
        Data = await Body(request)
        return await Fun(request, lambda F, M: F.Save(M, Data))

    @app.get("/api/fun/events/{event_id}/render")
    async def FunRender(request: Request, event_id: str):
        return await Fun(request, lambda F, M: F.Render(M, event_id))

    @app.get("/api/fun/events/{event_id}/banner")
    async def FunBanner(request: Request, event_id: str):
        Data = await Fun(request, lambda F, M: F.BannerOf(M, event_id))
        if not Data:
            raise HTTPException(404, "Sin banner")
        Kind = "image/png" if Data[:4] == b"\x89PNG" else "image/gif" if Data[:4] == b"GIF8" else "image/webp" if Data[:4] == b"RIFF" else "image/jpeg"
        return Response(Data, media_type=Kind, headers={"Cache-Control": "private, no-store"})

    @app.post("/api/fun/events/{event_id}/{action}")
    async def FunAction(request: Request, event_id: str, action: str):
        Data = await Body(request) if action == "finish" else {}
        Calls = {"preview": lambda F, M: F.Preview(M, event_id), "publish": lambda F, M: F.Publish(M, event_id),
                 "discard": lambda F, M: F.Discard(M, event_id), "finish": lambda F, M: F.Finish(M, event_id, Data),
                 "cancel": lambda F, M: F.Cancel(M, event_id)}
        if action not in Calls:
            raise HTTPException(404, "No existe")
        return await Fun(request, Calls[action])

    @app.get("/api/fun/giveaways")
    async def FunGiveaways(request: Request):
        return await Fun(request, lambda F, M: F.Giveaways(M))

    @app.get("/api/fun/drops")
    async def FunDrops(request: Request):
        return await Fun(request, lambda F, M: F.Drops(M))

    @app.post("/api/fun/giveaways")
    async def FunGiveawayPublish(request: Request):
        Data = await Body(request)
        return await Fun(request, lambda F, M: F.GiveawayPublish(M, Data))

    @app.post("/api/fun/drops")
    async def FunDropCreate(request: Request):
        Data = await Body(request)
        return await Fun(request, lambda F, M: F.DropCreate(M, Data))

    @app.post("/api/fun/giveaways/{name}")
    async def FunGiveawayDraft(request: Request, name: str):
        Data = await Body(request)
        Calls = {"render": lambda F, M: F.GiveawayRender(M, Data), "preview": lambda F, M: F.GiveawayPreview(M, Data)}
        if name not in Calls:
            raise HTTPException(404, "No existe")
        return await Fun(request, Calls[name])

    @app.post("/api/fun/drops/{name}")
    async def FunDropDraft(request: Request, name: str):
        Data = await Body(request)
        Calls = {"render": lambda F, M: F.DropRender(M, Data), "preview": lambda F, M: F.DropPreview(M, Data)}
        if name not in Calls:
            raise HTTPException(404, "No existe")
        return await Fun(request, Calls[name])

    @app.post("/api/fun/giveaways/{gw_id}/{action}")
    async def FunGiveawayAct(request: Request, gw_id: str, action: str):
        Data = await Body(request) if action == "reroll" else {}
        return await Fun(request, lambda F, M: F.GiveawayAct(M, gw_id, action, Data))

    @app.post("/api/fun/drops/{drop_id}/{action}")
    async def FunDropAct(request: Request, drop_id: str, action: str):
        return await Fun(request, lambda F, M: F.DropAct(M, drop_id, action))

    @app.get("/api/fun/anime")
    async def FunAnime(request: Request):
        return await Fun(request, lambda F, M: F.AnimeOverview(M))

    @app.get("/api/fun/anime/members")
    async def FunAnimeMembers(request: Request, q: str = ""):
        return await Fun(request, lambda F, M: F.AnimeMembers(M, q[:50]))

    @app.get("/api/fun/anime/schedule.png")
    async def FunAnimeImage(request: Request):
        Png = await Fun(request, lambda F, M: F.AnimeImage(M))
        return Response(Png, media_type="image/png", headers={"Cache-Control": "private, no-store"})

    @app.get("/api/fun/anime/{show_id}/cover.jpg")
    async def FunAnimeCover(request: Request, show_id: str):
        Jpeg = await Fun(request, lambda F, M: F.AnimeCover(M, show_id))
        if not Jpeg:
            raise HTTPException(404, "Sin portada")
        return Response(Jpeg, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})

    @app.post("/api/fun/anime")
    async def FunAnimeSave(request: Request):
        if int(request.headers.get("content-length") or 0) > FUN_BODY_MAX:
            raise HTTPException(413, "La portada pesa demasiado (máximo 8 MB).")
        Data = await Body(request)
        return await Fun(request, lambda F, M: F.AnimeSave(M, Data))

    @app.post("/api/fun/anime/{name}")
    async def FunAnimeTeam(request: Request, name: str):
        Data = await Body(request) if name == "settings" else {}
        Calls = {"settings": lambda F, M: F.AnimeSettingsSave(M, Data), "publish": lambda F, M: F.AnimePublish(M)}
        if name not in Calls:
            raise HTTPException(404, "No existe")
        return await Fun(request, Calls[name])

    @app.post("/api/fun/anime/{show_id}/{action}")
    async def FunAnimeAct(request: Request, show_id: str, action: str):
        Data = await Body(request) if action == "aired" else {}
        Calls = {"remove": lambda F, M: F.AnimeRemove(M, show_id), "aired": lambda F, M: F.AnimeAired(M, show_id, Data)}
        if action not in Calls:
            raise HTTPException(404, "No existe")
        return await Fun(request, Calls[action])

    async def Fresh(request: Request):
        """Admin actions: the session must have started in the last 72 hours."""
        Session = await app.state.sessions.Get(request.cookies.get(COOKIE))
        Created = (Session or {}).get("created_at")
        if not isinstance(Created, datetime):
            raise HTTPException(403, RELOGIN)
        if not Created.tzinfo:
            Created = Created.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - Created > FRESH:
            raise HTTPException(403, RELOGIN)

    @app.get("/api/staff")
    async def StaffOverview(request: Request):
        return await Staff(request, lambda S, M: S.Overview(M))

    @app.get("/api/staff/quota")
    async def StaffQuota(request: Request):
        return await Staff(request, lambda S, M: S.Quota(M))

    @app.get("/api/staff/infractions")
    async def StaffInfractions(request: Request, scope: str = "active", staff: str = ""):
        return await Staff(request, lambda S, M: S.Infractions(M, scope, staff or None))

    @app.get("/api/staff/loa")
    async def StaffLOA(request: Request):
        return await Staff(request, lambda S, M: S.LOAs(M))

    async def Body(request: Request) -> dict:
        try:
            Data = await request.json()
        except Exception:
            Data = None
        if not isinstance(Data, dict):
            raise HTTPException(400, "Petición no válida")
        return Data

    @app.post("/api/staff/loa/preview")
    async def StaffLOAPreview(request: Request):
        Data = await Body(request)
        return await Staff(request, lambda S, M: S.LOAPreview(M, Data))

    @app.post("/api/staff/loa")
    async def StaffLOARequest(request: Request):
        Data = await Body(request)
        return await Staff(request, lambda S, M: S.LOARequest(M, Data))

    @app.post("/api/staff/loa/cancel")
    async def StaffLOACancel(request: Request):
        return await Staff(request, lambda S, M: S.LOACancel(M))

    @app.get("/api/staff/infractions/options")
    async def StaffInfractionOptions(request: Request):
        return await Staff(request, lambda S, M: S.IssueOptions(M))

    @app.post("/api/staff/infractions/preview")
    async def StaffInfractionPreview(request: Request):
        Data = await Body(request)
        return await Staff(request, lambda S, M: S.IssuePreview(M, Data))

    @app.post("/api/staff/infractions")
    async def StaffInfractionIssue(request: Request):
        Data = await Body(request)
        await Fresh(request)
        return await Staff(request, lambda S, M: S.Issue(M, Data))

    @app.post("/api/staff/infractions/void")
    async def StaffInfractionVoid(request: Request):
        Data = await Body(request)
        await Fresh(request)
        return await Staff(request, lambda S, M: S.Void(M, Data))

    @app.get("/api/staff/promotions/options")
    async def StaffPromoteOptions(request: Request):
        return await Staff(request, lambda S, M: S.PromoteOptions(M))

    @app.post("/api/staff/promotions/preview")
    async def StaffPromotePreview(request: Request):
        Data = await Body(request)
        return await Staff(request, lambda S, M: S.PromotePreview(M, Data))

    @app.post("/api/staff/promotions")
    async def StaffPromote(request: Request):
        Data = await Body(request)
        await Fresh(request)
        return await Staff(request, lambda S, M: S.Promote(M, Data))

    @app.get("/api/staff/promotions")
    async def StaffPromotions(request: Request, staff: str = ""):
        return await Staff(request, lambda S, M: S.Promotions(M, staff or None))

    @app.get("/api/staff/suspensions")
    async def StaffSuspensions(request: Request):
        return await Staff(request, lambda S, M: S.Suspensions(M))

    @app.get("/api/staff/expedientes")
    async def StaffDossiers(request: Request):
        return await Staff(request, lambda S, M: S.Dossiers(M))

    @app.get("/api/staff/expedientes/{number}/imagen")
    async def StaffDossierImage(request: Request, number: int):
        return await Staff(request, lambda S, M: S.DossierImage(M, number))

    @app.post("/api/staff/expedientes/preview")
    async def StaffDossierPreview(request: Request):
        Data = await Body(request)
        return await Staff(request, lambda S, M: S.DossierPreview(M, Data))

    @app.post("/api/staff/expedientes")
    async def StaffDossierCreate(request: Request):
        Data = await Body(request)
        return await Staff(request, lambda S, M: S.DossierCreate(M, Data))

    @app.get("/api/staff/members/{user_id}")
    async def StaffMember(request: Request, user_id: str):
        return await Staff(request, lambda S, M: S.Profile(M, user_id))

    @app.get("/api/vip")
    async def Vip(request: Request):
        Member = await CurrentMember(request)
        if not backend.vip:
            raise HTTPException(503, "La sección VIP no está disponible")
        return await backend.vip.Page(Member)

    def City():
        if not backend.city:
            raise HTTPException(503, "La ciudad no está disponible")
        return backend.city

    @app.get("/api/city")
    async def CityMap(request: Request):
        Member = await CurrentMember(request)
        return await City().Map(Member)

    @app.post("/api/city/{action}")
    async def CityAction(request: Request, action: str):
        from core.city.rules import CityError

        Member = await CurrentMember(request)
        if action not in ("buy", "leave"):
            raise HTTPException(404, "No encontrado")
        Data = await Body(request)
        try:
            return await (City().Buy if action == "buy" else City().Leave)(Member, Data)
        except CityError as e:
            raise HTTPException(e.status, str(e))

    async def CityCall(fn):
        from core.city.rules import CityError

        try:
            return await fn()
        except CityError as e:
            raise HTTPException(e.status, str(e))

    @app.get("/api/city/home/{home}")
    async def CityHome(request: Request, home: str):
        Member = await CurrentMember(request)
        return await CityCall(lambda: City().Home(Member, home))

    @app.post("/api/city/home/{home}/{action}")
    async def CityHomeAction(request: Request, home: str, action: str):
        Member = await CurrentMember(request)
        if action not in ("upgrade", "buy", "place", "store", "sell"):
            raise HTTPException(404, "No encontrado")
        Data = await Body(request)
        return await CityCall(lambda: City().HomeAction(Member, home, action, Data))

    @app.post("/api/city/visit/{home}/{action}")
    async def CityVisit(request: Request, home: str, action: str):
        Member = await CurrentMember(request)
        if action not in ("here", "leave", "kick", "privacy", "friend", "playlist"):
            raise HTTPException(404, "No encontrado")
        Data = await Body(request)
        return await CityCall(lambda: City().Visit(Member, home, action, Data))

    @app.get("/api/city/avatar")
    async def CityAvatar(request: Request):
        Member = await CurrentMember(request)
        return await CityCall(lambda: City().Avatar(Member))

    @app.post("/api/city/avatar/{action}")
    async def CityAvatarAction(request: Request, action: str):
        Member = await CurrentMember(request)
        if action not in ("look", "buy", "sell", "profile"):
            raise HTTPException(404, "No encontrado")
        Data = await Body(request)
        return await CityCall(lambda: City().AvatarAction(Member, action, Data))

    @app.get("/api/city/pets")
    async def CityPets(request: Request):
        Member = await CurrentMember(request)
        return await CityCall(lambda: City().Pets(Member))

    @app.post("/api/city/pets/{action}")
    async def CityPetAction(request: Request, action: str):
        Member = await CurrentMember(request)
        if action not in ("buy", "use"):
            raise HTTPException(404, "No encontrado")
        Data = await Body(request)
        return await CityCall(lambda: City().PetAction(Member, action, Data))

    @app.get("/api/plaza/me")
    async def PlazaMe(request: Request):
        Member = await CurrentMember(request)
        Me = await CityCall(lambda: City().PlazaMe(Member))
        Me["chat"] = await backend.plaza.Status(Member.guild) if backend.plaza else {"on": False}
        Me["tea"] = await backend.tea.Current(Member.guild.id, Member.id) if backend.tea else None
        return Me

    def Fishing():
        if not backend.fishing:
            raise HTTPException(503, "La pesca no está disponible.")
        return backend.fishing

    @app.get("/api/plaza/fish")
    async def FishState(request: Request):
        Member = await CurrentMember(request)
        return await Fishing().State(Member.guild.id, Member.id)

    @app.post("/api/plaza/fish/{action}")
    async def FishAction(request: Request, action: str):
        Member = await CurrentMember(request)
        F, G, U = Fishing(), Member.guild.id, Member.id
        Data = await Body(request)
        if action == "cast":
            return await CityCall(lambda: F.Cast(G, U, Data.get("power"), Data.get("night")))
        if action == "hook":
            return await CityCall(lambda: F.Hook(G, U, Data.get("cast")))
        if action == "land":
            Out = await CityCall(lambda: F.Land(G, U, Data.get("cast"), Data.get("ok") is True))
            if Out.get("landed") and Out["fish"]["rarity"] in ("epico", "legendario") and backend.plaza:
                try:
                    await backend.plaza.Announce(Member.guild.id, f"🎣 ¡{Member.display_name} pescó: {Out['fish']['name']} "
                                                                  f"({Out['fish']['rarity_name'].lower()}), {Out['size']} cm!")
                except Exception:
                    pass  # the catch counts even if the chat can't say it
            return Out
        if action == "sell":
            return await CityCall(lambda: F.Sell(G, U))
        if action == "upgrade":
            return await CityCall(lambda: F.Upgrade(G, U))
        raise HTTPException(404, "No encontrado")

    def Cart():
        if not backend.cart:
            raise HTTPException(503, "Las vías no están disponibles.")
        return backend.cart

    @app.get("/api/plaza/cart")
    async def CartState(request: Request):
        Member = await CurrentMember(request)
        return await Cart().State(Member.guild.id, Member.id)

    @app.post("/api/plaza/cart/{action}")
    async def CartAction(request: Request, action: str):
        Member = await CurrentMember(request)
        C, G, U = Cart(), Member.guild.id, Member.id
        Data = await Body(request)
        if action == "start":
            return await CityCall(lambda: C.Start(G, U))
        if action == "finish":
            Avatar = getattr(getattr(Member, "display_avatar", None), "url", None)
            Out = await CityCall(lambda: C.Finish(G, U, Data.get("run"), Data.get("score"), Data.get("stations"),
                                                  name=Member.display_name, avatar=Avatar))
            if Out.get("top_of_week") and backend.plaza:
                try:
                    await backend.plaza.Announce(G, f"🛤️ ¡{Member.display_name} va primero esta semana en las vías del Sótano: "
                                                    f"{Out['score']:,} puntos!".replace(",", "."))
                except Exception:
                    pass
            return Out
        raise HTTPException(404, "No encontrado")

    def Ramen():
        if not backend.ramen:
            raise HTTPException(503, "El puesto de ramen no está disponible.")
        return backend.ramen

    @app.get("/api/plaza/ramen")
    async def RamenState(request: Request):
        Member = await CurrentMember(request)
        return await Ramen().State(Member.guild.id, Member.id)

    @app.post("/api/plaza/ramen/{action}")
    async def RamenAction(request: Request, action: str):
        Member = await CurrentMember(request)
        Data = await Body(request)
        if action == "start":
            return await CityCall(lambda: Ramen().Start(Member.guild.id, Member.id, Data.get("mode")))
        if action == "finish":
            Avatar = getattr(getattr(Member, "display_avatar", None), "url", None)
            Out = await CityCall(lambda: Ramen().Finish(Member.guild.id, Member.id, Data.get("shift"), Data.get("log"),
                                                      name=Member.display_name, avatar=Avatar))
            if Out.get("top_of_week") and backend.plaza:
                try:
                    await backend.plaza.Announce(Member.guild.id, f"🍜 ¡{Member.display_name} va primero esta semana en "
                                                                  f"el puesto de ramen (modo infinito): {Out['bowls']:,} cuencos!".replace(",", "."))
                except Exception:
                    pass
            return Out
        raise HTTPException(404, "No encontrado")

    def Sacks():
        if not backend.sacks:
            raise HTTPException(503, "Atrapabolsas no está disponible.")
        return backend.sacks

    @app.get("/api/plaza/sacks")
    async def SacksState(request: Request):
        Member = await CurrentMember(request)
        return await Sacks().State(Member.guild.id, Member.id)

    @app.post("/api/plaza/sacks/{action}")
    async def SacksAction(request: Request, action: str):
        Member = await CurrentMember(request)
        Data = await Body(request)
        if action == "start":
            return await CityCall(lambda: Sacks().Start(Member.guild.id, Member.id, Data.get("mode")))
        if action == "finish":
            Avatar = getattr(getattr(Member, "display_avatar", None), "url", None)
            Out = await CityCall(lambda: Sacks().Finish(Member.guild.id, Member.id, Data.get("game"), Data.get("log"),
                                                      name=Member.display_name, avatar=Avatar))
            if Out.get("top_of_week") and backend.plaza:
                try:
                    await backend.plaza.Announce(Member.guild.id, f"🍃 ¡{Member.display_name} va primero esta semana en "
                                                                  f"Atrapabolsas (modo infinito): {Out['sacks']:,} sacos!".replace(",", "."))
                except Exception:
                    pass
            return Out
        raise HTTPException(404, "No encontrado")

    def Tea():
        if not backend.tea:
            raise HTTPException(503, "La Casa de té está cerrada.")
        return backend.tea

    @app.get("/api/plaza/tea")
    async def TeaState(request: Request):
        Member = await CurrentMember(request)
        return await Tea().State(Member.guild.id, Member.id)

    @app.post("/api/plaza/tea/buy")
    async def TeaBuy(request: Request):
        """Xiao Yue serves you a tea; the Worker tells the live room, so everyone sees the cup in your hand."""
        Member = await CurrentMember(request)
        Data = await Body(request)
        return await CityCall(lambda: Tea().Buy(Member.guild.id, Member.id, Data.get("tea")))

    @app.post("/api/plaza/say")
    async def PlazaSay(request: Request):
        """A chat message from the Plaza: it goes to the Discord channel, and the Worker passes it to the live room."""
        from core.city.chat import ChatError

        Member = await CurrentMember(request)
        if not backend.plaza:
            raise HTTPException(409, "El chat de la Plaza está apagado.")
        Data = await Body(request)
        try:
            return await backend.plaza.Say(Member, Data.get("text"))
        except ChatError as e:
            raise HTTPException(e.status, str(e))

    @app.get("/api/plaza/mini/{user_id}.png")
    async def PlazaMini(request: Request, user_id: str):
        Member = await CurrentMember(request)
        Png = await CityCall(lambda: City().Mini(Member, user_id))
        return Response(Png, media_type="image/png", headers={"Cache-Control": "private, max-age=604800"})

    PICTURE_TYPES = {"image/png", "image/jpeg", "image/gif", "image/webp"}
    PICTURE_MAX = 8 * 1024 * 1024

    @app.post("/api/city/picture/{item_id}")
    async def CityPictureUpload(request: Request, item_id: str):
        Member = await CurrentMember(request)
        Type = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
        if Type not in PICTURE_TYPES:
            raise HTTPException(415, "Sube una imagen PNG, JPG, GIF o WEBP.")
        if int(request.headers.get("content-length") or 0) > PICTURE_MAX:
            raise HTTPException(413, "La imagen pesa más de 8 MB.")
        Data = b""
        async for Chunk in request.stream():
            Data += Chunk
            if len(Data) > PICTURE_MAX:
                raise HTTPException(413, "La imagen pesa más de 8 MB.")
        return await CityCall(lambda: City().SetPicture(Member, item_id, Data, Type))

    @app.get("/api/city/picture/{item_id}")
    async def CityPicture(request: Request, item_id: str):
        Member = await CurrentMember(request)
        Url = await CityCall(lambda: City().PictureUrl(Member, item_id))
        return RedirectResponse(Url, status_code=302, headers={"Cache-Control": "private, max-age=600"})

    @app.get("/api/health")
    async def Health():
        return {"ok": True, "guild": backend.guild() is not None}

    @app.exception_handler(HTTPException)
    async def Errors(request: Request, exc: HTTPException):
        Out = {"error": exc.detail}
        if exc.detail == RELOGIN:
            Out["relogin"] = True
        return JSONResponse(Out, status_code=exc.status_code)

    return app
