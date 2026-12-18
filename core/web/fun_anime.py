"""
Entretenimiento → Anime on the website: the same weekly schedule as /anime (cogs/Modules/Growth/anime.py). The growth
role sees the tab; managing the schedule asks what Discord asks: administration or the anime team role from
/config → Crecimiento y Entretenimiento → Anime. The settings themselves (roles, channels, reminders) are for admins,
like /config.

  GET  /api/fun/anime                 -> settings, the shows (next airing, episode), airings waiting to be marked,
                                         the team, channels and roles for the settings
  GET  /api/fun/anime/members?q=      -> people to pick as the streamer
  GET  /api/fun/anime/schedule.png    -> the schedule image, as /horario anime draws it
  GET  /api/fun/anime/{id}/cover.jpg  -> the show's cover (a 360x504 poster)
  POST /api/fun/anime                 -> add or change a show {id?, title, day, time, streamer, episode, total,
                                         cover?: data URL to set it | false to take it away}
  POST /api/fun/anime/{id}/remove     -> /anime quitar
  POST /api/fun/anime/{id}/aired      -> how many episodes were shown {key, n} (the button the streamer gets)
  POST /api/fun/anime/settings        -> roles, channels and reminders (admins)
  POST /api/fun/anime/publish         -> 📤 Publicar horario
"""

from datetime import datetime, timedelta, timezone

from core.anime import COVERS, DAYS, SHOWS, Clocks, CoverJpeg, EpisodeText, Finished, NextAt, ParseTime, ZONES

MAX_SHOWS = 30
TITLE_MAX = 80
MEMBERS_MAX = 25


def CanAnime(member, settings: dict) -> bool:
    """The same rule as /anime (cogs/Modules/Growth/anime.CanRun)."""
    from core.ticket_access import IsAdmin

    return IsAdmin(member) or any(R.id == settings.get("team_role") for R in getattr(member, "roles", []))


def IsAdmin(member) -> bool:
    from core.ticket_access import IsAdmin as Admin

    return Admin(member)


def Mark(key: str) -> str:
    """'2026-12-18T21:00' (an airing) -> '202612182100' (what the Discord buttons store)."""
    return key.replace("-", "").replace("T", "").replace(":", "")


class Anime:
    """Mixed into core.web.fun.WebFun. Needs self.anime_settings() / self.anime_save(changes) and, on self.bot,
    anime_refresh(guild), anime_publish(guild) -> text, anime_image(guild) -> PNG bytes."""

    async def NeedAnime(self, member) -> dict:
        from core.web.fun import FunError, IsGrowth

        if not IsGrowth(member):
            raise FunError(403, "Entretenimiento es solo para el equipo de Crecimiento.")
        if not self.anime_settings:
            raise FunError(503, "El anime no está disponible ahora mismo.")
        S = await self.anime_settings()
        if not CanAnime(member, S):
            raise FunError(403, "Solo el equipo de anime (o la administración) gestiona el horario, igual que /anime.")
        return S

    def Show(self, guild, doc: dict, now: datetime, offset: int) -> dict:
        Next = NextAt(doc, now, offset)
        return {
            "id": doc["_id"], "title": doc["title"], "day": doc["day"], "day_name": DAYS[doc["day"]],
            "time": f"{doc['hour']:02d}:{doc['minute']:02d}", "streamer": self.Person(guild, doc.get("streamer") or 0),
            "episode": int(doc.get("episode") or 1), "total": doc.get("total"), "episode_text": EpisodeText(doc),
            "finished": Finished(doc), "next": Next.isoformat(), "clocks": Clocks(Next, offset),
            "cover": f"/api/fun/anime/{doc['_id']}/cover.jpg?v={doc['cover']}" if doc.get("cover") else None,
        }

    def Pending(self, guild, doc: dict, now: datetime) -> list[dict]:
        """Airings that started and nobody marked yet (newest first, the last two weeks)."""
        Out = []
        for Key, Steps in (doc.get("done") or {}).items():
            if "start" not in Steps or Mark(Key) in (doc.get("marked") or []):
                continue
            try:
                At = datetime.strptime(Key, "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if At < now - timedelta(days=14):
                continue
            Out.append({"show": doc["_id"], "title": doc["title"], "key": Mark(Key), "at": At.isoformat(), "episode_text": EpisodeText(doc)})
        return sorted(Out, key=lambda P: P["at"], reverse=True)

    async def AnimeOverview(self, member) -> dict:
        S = await self.NeedAnime(member)
        G, Now_, Off = self.guild(), datetime.now(timezone.utc), await self.offset()
        Docs = sorted(await self.db[SHOWS].find({"guild_id": G.id}).to_list(length=None), key=lambda D: (D["day"], D["hour"], D["minute"]))
        Team = [M for M in getattr(G, "members", []) if not getattr(M, "bot", False)
                and any(R.id == S.get("team_role") for R in getattr(M, "roles", []))] if S.get("team_role") else []

        def Named(value, kind):
            Thing = (G.get_role if kind == "role" else G.get_channel)(value or 0)
            return {"id": str(value), "name": Thing.name} if Thing else None

        Posted = S.get("schedule_message")
        return {
            "admin": IsAdmin(member),
            "settings": {
                "team_role": Named(S.get("team_role"), "role"), "stage": Named(S.get("stage"), "channel"),
                "channel": Named(S.get("channel"), "channel"), "ping_role": Named(S.get("ping_role"), "role"),
                "staff_channel": Named(S.get("staff_channel"), "channel"),
                "remind_minutes": int(S.get("remind_minutes") or 15), "staff_minutes": int(S.get("staff_minutes") or 60),
                "posted": Named(Posted["channel"], "channel") if Posted else None, "utc_offset": Off,
            },
            "days": DAYS,
            "zones": [{"name": N, "code": C, "flag": F, "zone": Z} for N, C, F, Z in ZONES],
            "shows": [self.Show(G, D, Now_, Off) for D in Docs],
            "pending": [P for D in Docs for P in self.Pending(G, D, Now_)],
            "team": [self.Person(G, M.id) for M in sorted(Team, key=lambda M: M.display_name.lower())],
            "channels": [{"id": str(C.id), "name": C.name} for C in getattr(G, "text_channels", [])],
            "voice": [{"id": str(C.id), "name": C.name} for C in getattr(G, "voice_channels", []) + getattr(G, "stage_channels", [])],
            "roles": [{"id": str(R.id), "name": R.name} for R in sorted(getattr(G, "roles", []), key=lambda R: -getattr(R, "position", 0))
                      if R.name != "@everyone" and not getattr(R, "managed", False)],
            "max_shows": MAX_SHOWS,
        }

    async def AnimeMembers(self, member, query: str) -> dict:
        await self.NeedAnime(member)
        Q = (query or "").strip().lower()
        Found = [M for M in getattr(self.guild(), "members", []) if not getattr(M, "bot", False)
                 and (not Q or Q in M.display_name.lower() or Q in (getattr(M, "name", "") or "").lower())]
        Found.sort(key=lambda M: M.display_name.lower())
        return {"members": [self.Person(self.guild(), M.id) for M in Found[:MEMBERS_MAX]]}

    async def AnimeImage(self, member) -> bytes:
        await self.NeedAnime(member)
        return await self.bot.anime_image(self.guild())

    async def AnimeCover(self, member, show_id: str) -> bytes | None:
        await self.NeedAnime(member)
        Doc = await self.db[COVERS].find_one({"_id": str(show_id)})
        Show = await self.db[SHOWS].find_one({"_id": str(show_id), "guild_id": self.guild().id}) if Doc else None
        return bytes(Doc["data"]) if Show else None

    async def SetCover(self, show_id: str, value) -> dict:
        """value: a data URL (the new cover) or False (none). Returns what to $set on the show."""
        import asyncio
        import time

        from bson.binary import Binary

        from core.web.fun import Banner, FunError

        if value is False:
            await self.db[COVERS].delete_one({"_id": show_id})
            return {"cover": None}
        Raw, _ = Banner(str(value))
        try:
            Jpeg = await asyncio.to_thread(CoverJpeg, Raw)
        except ValueError:
            raise FunError(400, "No pude leer la portada.")
        await self.db[COVERS].update_one({"_id": show_id}, {"$set": {"data": Binary(Jpeg)}}, upsert=True)
        return {"cover": int(time.time())}

    async def AnimeSave(self, member, body: dict) -> dict:
        """Adds a show (no id) or changes one, checked like /anime añadir and /anime editar."""
        from core.economy.shop import NewId
        from core.web.fun import FunError

        await self.NeedAnime(member)
        G = self.guild()
        Title = " ".join(str(body.get("title") or "").split())
        if not Title or len(Title) > TITLE_MAX:
            raise FunError(400, f"El título tiene que tener entre 1 y {TITLE_MAX} caracteres.")
        Day = body.get("day")
        if not isinstance(Day, int) or isinstance(Day, bool) or not 0 <= Day <= 6:
            raise FunError(400, "Elige el día.")
        try:
            H, M = ParseTime(str(body.get("time") or ""))
        except (ValueError, IndexError):
            raise FunError(400, "La hora va como 21:00.")
        Streamer = G.get_member(int(body["streamer"])) if str(body.get("streamer") or "").isdigit() else None
        if not Streamer or getattr(Streamer, "bot", False):
            raise FunError(400, "Elige quién lo transmite.")

        def Number(key, low, what, optional=False):
            V = body.get(key)
            if optional and V in (None, "", 0, "0"):
                return None
            if not str(V).isdigit() or not low <= int(V) <= 5000:
                raise FunError(400, f"{what} tiene que ser un número entre {low} y 5000.")
            return int(V)

        Episode = Number("episode", 1, "El episodio")
        Total = Number("total", 1, "El total", optional=True)
        Fields = {"title": Title, "day": Day, "hour": H, "minute": M, "streamer": Streamer.id, "episode": Episode, "total": Total}
        Cover = body.get("cover")
        if Cover not in (None, False) and not (isinstance(Cover, str) and Cover.startswith("data:image/")):
            raise FunError(400, "La portada tiene que ser una imagen (PNG, JPG, GIF o WEBP).")
        if body.get("id"):
            if Cover is not None and await self.db[SHOWS].count_documents({"_id": str(body["id"]), "guild_id": G.id}):
                Fields |= await self.SetCover(str(body["id"]), Cover)
            Doc = await self.db[SHOWS].find_one_and_update({"_id": str(body["id"]), "guild_id": G.id}, {"$set": Fields}, return_document=True)
            if not Doc:
                raise FunError(404, "Ese anime ya no está en el horario.")
            Message = f"✏️ {Title} actualizado."
        else:
            if await self.db[SHOWS].count_documents({"guild_id": G.id}) >= MAX_SHOWS:
                raise FunError(400, f"Máximo {MAX_SHOWS} animes en el horario.")
            Doc = {"_id": NewId(8), "guild_id": G.id, **Fields, "done": {}, "marked": []}
            if Cover:
                Doc |= await self.SetCover(Doc["_id"], Cover)
            await self.db[SHOWS].insert_one(Doc)
            Message = f"📺 {Title} añadido: {DAYS[Day]} {H:02d}:{M:02d}."
        await self.Refresh(G)
        return {"ok": True, "message": Message, "show": self.Show(G, Doc, datetime.now(timezone.utc), await self.offset())}

    async def AnimeRemove(self, member, show_id: str) -> dict:
        from core.web.fun import FunError

        await self.NeedAnime(member)
        Doc = await self.db[SHOWS].find_one_and_delete({"_id": str(show_id), "guild_id": self.guild().id})
        if not Doc:
            raise FunError(404, "Ese anime ya no está en el horario.")
        await self.db[COVERS].delete_one({"_id": Doc["_id"]})
        await self.Refresh(self.guild())
        return {"ok": True, "message": f"🗑️ {Doc['title']} quitado del horario."}

    async def AnimeAired(self, member, show_id: str, body: dict) -> dict:
        """Like the buttons the streamer gets in Discord: each airing is marked once."""
        from core.web.fun import FunError, IsGrowth

        Doc = await self.db[SHOWS].find_one({"_id": str(show_id), "guild_id": self.guild().id})
        if not Doc:
            raise FunError(404, "Ese anime ya no está en el horario.")
        S = await self.anime_settings() if self.anime_settings else {}
        if not IsGrowth(member) or (member.id != Doc.get("streamer") and not CanAnime(member, S)):
            raise FunError(403, "Solo quien transmite o el equipo de anime.")
        Key, N = str(body.get("key") or ""), body.get("n")
        if not (len(Key) == 12 and Key.isdigit()) or N not in (0, 1, 2, 3):
            raise FunError(400, "Elige cuántos episodios se emitieron.")
        Done = await self.db[SHOWS].find_one_and_update(
            {"_id": Doc["_id"], "marked": {"$ne": Key}},
            {"$inc": {"episode": N}, "$push": {"marked": {"$each": [Key], "$slice": -20}}}, return_document=True)
        if not Done:
            raise FunError(409, "Esta transmisión ya se marcó.")
        Text = (f"✅ Apuntado: {N} episodio{'s' if N != 1 else ''} de {Done['title']}. La próxima vez toca el {EpisodeText(Done)}."
                if N else f"❌ Apuntado: {Done['title']} no se emitió esta vez.")
        if Finished(Done):
            Text += " 🎉 ¡Se terminó el anime! Puedes quitarlo del horario."
        await self.Refresh(self.guild())
        return {"ok": True, "message": Text}

    async def AnimeSettingsSave(self, member, body: dict) -> dict:
        """Roles, channels and reminders, like /config → Anime. Only admins, like /config."""
        from core.web.fun import FunError

        await self.NeedAnime(member)
        if not IsAdmin(member):
            raise FunError(403, "Los ajustes del anime son de la administración, igual que /config.")
        G, Changes = self.guild(), {}

        def Pick(key, kind, required=False):
            V = body.get(key)
            if V in (None, ""):
                if required:
                    raise FunError(400, "Falta el rol del equipo de anime." if kind == "role" else "Falta un canal.")
                return None
            if not str(V).isdigit():
                raise FunError(400, "Elige de la lista.")
            Thing = G.get_role(int(V)) if kind == "role" else G.get_channel(int(V))
            if not Thing:
                raise FunError(400, "Ese rol o canal ya no existe.")
            return Thing.id

        for Key, Kind, Required in (("team_role", "role", True), ("stage", "channel", False), ("channel", "channel", False),
                                    ("ping_role", "role", False), ("staff_channel", "channel", False)):
            if Key in body:
                Changes[Key] = Pick(Key, Kind, Required)
        for Key, High in (("remind_minutes", 720), ("staff_minutes", 1440)):
            if Key in body:
                V = body[Key]
                if not str(V).isdigit() or not 1 <= int(V) <= High:
                    raise FunError(400, f"Los minutos van de 1 a {High}.")
                Changes[Key] = int(V)
        if not Changes:
            raise FunError(400, "No hay nada que guardar.")
        await self.anime_save(Changes)
        return {"ok": True, "message": "✅ Ajustes guardados."}

    async def AnimePublish(self, member) -> dict:
        from core.web.fun import FunError

        S = await self.NeedAnime(member)
        if not S.get("channel"):
            raise FunError(400, "Elige primero el canal de avisos: ahí se publica el horario.")
        Text = await self.bot.anime_publish(self.guild())
        if Text.startswith("❌"):
            raise FunError(400, Text.removeprefix("❌ "))
        return {"ok": True, "message": Text}

    async def Refresh(self, guild):
        Refresh = getattr(self.bot, "anime_refresh", None)
        if Refresh:
            try:
                await Refresh(guild)
            except Exception:  # the schedule in Discord is a nicety: never fail the change for it
                pass
