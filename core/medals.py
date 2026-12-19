"""
Medals (collection "medals", one document per member): achievements earned by doing things in the server, the city
and the Plaza, each with a bronze, silver and gold tier (Booster has one). Earning a tier pays REWARDS[tier] coins,
once. A tier, once earned, is kept forever (Booster only while you boost). Each member picks up to FEATURED medals
to show first (on /perfil, the website and the Vitrina de medallas in their house); /medallas shows them all.

Medals earned before the system existed (the first time someone is checked) are given without coins, so the
economy doesn't get a flood of coins on day one.

The staff medals (roles chosen in /config → Mando Central) aren't here: they stay roles, with their own icons
(core/staff/medals.py), and are shown next to these.

Art: core/medal_art.py.
"""

import asyncio
import logging
from datetime import datetime, timezone

from core.economy.constants import USERS

logger = logging.getLogger(__name__)

COLLECTION = "medals"
STATS = "medal_stats"  # things nothing else counts: the days you walk into the Plaza
REWARDS = (200, 600, 1500)
FEATURED = 5
TIER_NAMES = ("Bronce", "Plata", "Oro")

# id, name, group, what each tier asks (text), the tiers' numbers (None: a special rule, see Progress), unit
MEDALS = [
    {"id": "charlatan", "name": "Charlatán", "group": "Servidor", "unit": "mensajes",
     "tiers": [1000, 10000, 50000], "how": "Mensajes en los canales que dan puntos."},
    {"id": "veterano", "name": "Veterano", "group": "Servidor", "unit": "días",
     "tiers": [30, 180, 365], "how": "Días en el servidor."},
    {"id": "escalador", "name": "Escalador", "group": "Servidor", "unit": "puntos",
     "tiers": [None, None, None], "how": "Bronce y plata: llegar a los roles de nivel 2.º y 3.º. Oro: estar en el top 10 del ranking."},
    {"id": "querido", "name": "Querido", "group": "Servidor", "unit": "karma",
     "tiers": [10, 50, 200], "how": "Karma recibido."},
    {"id": "madrugador", "name": "Madrugador", "group": "Servidor", "unit": "días seguidos",
     "tiers": [7, 30, 100], "how": "Racha de días cumpliendo los mensajes diarios."},
    {"id": "fiestero", "name": "Fiestero", "group": "Servidor", "unit": "eventos",
     "tiers": [3, 15, None], "how": "Bronce y plata: apuntarte a eventos. Oro: ganar 3."},
    {"id": "moda", "name": "A la moda", "group": "Ciudad", "unit": "prendas",
     "tiers": [5, 15, None], "how": "Bronce y plata: prendas compradas. Oro: tener todas las de una línea."},
    {"id": "vecino", "name": "Vecino", "group": "Ciudad", "unit": "días",
     "tiers": [7, 90, 365], "how": "Días seguidos con casa en la ciudad."},
    {"id": "pescador", "name": "Pescador", "group": "Plaza", "unit": "peces",
     "tiers": [25, 250, 1000], "how": "Peces pescados en los muelles."},
    {"id": "maquinista", "name": "Maquinista", "group": "Plaza", "unit": "puntos",
     "tiers": [1500, 5000, 12000], "how": "Mejor partida en las vías del Sótano."},
    {"id": "chef", "name": "Chef", "group": "Plaza", "unit": "cuencos",
     "tiers": [50, 500, 2000], "how": "Cuencos servidos en el puesto de ramen."},
    {"id": "paseante", "name": "Paseante", "group": "Plaza", "unit": "días",
     "tiers": [5, 30, 100], "how": "Días distintos que entras a la Plaza."},
    {"id": "coleccionista", "name": "Coleccionista", "group": "Economía", "unit": "tiradas",
     "tiers": [50, 500, 2000], "how": "Tiradas de gacha."},
    {"id": "tahur", "name": "Tahúr", "group": "Economía", "unit": "partidas",
     "tiers": [100, 1000, 5000], "how": "Partidas de casino, en Discord y en la web."},
    {"id": "booster", "name": "Booster", "group": "Especial", "unit": None,
     "tiers": [None], "how": "Mejorar el servidor. Se luce mientras lo mejores."},
]
BY_ID = {M["id"]: M for M in MEDALS}


def Now() -> datetime:
    return datetime.now(timezone.utc)


def Days(since) -> int:
    if not since:
        return 0
    since = since.replace(tzinfo=timezone.utc) if since.tzinfo is None else since
    return max(0, (Now() - since).days)


_lines = None


def Lines() -> dict:
    """The avatar clothes by line (not the starting ones), worked out once."""
    global _lines
    if _lines is None:
        from core.city import avatar as AV

        Out = {}
        for I, V in AV.ITEMS.items():
            if V[3] != "inicial":
                Out.setdefault(V[3], set()).add(I)
        _lines = Out
    return _lines


def Reached(medal: dict, value: int, special: tuple = ()) -> int:
    """How many tiers `value` reaches. special: the tiers a special rule gave (True/False by tier)."""
    Got = 0
    for I, Need in enumerate(medal["tiers"]):
        Ok = special[I] if Need is None and I < len(special) else (Need is not None and value >= Need)
        if not Ok:
            break
        Got = I + 1
    return Got


class Medals:
    def __init__(self, db, economy):
        """economy: core.economy.service.EconomyService (the coins each tier pays)."""
        self.db = db
        self.eco = economy
        self.col = db[COLLECTION]
        self.stats = db[STATS]

    async def Setup(self):
        await self.col.create_index([("guild_id", 1), ("user_id", 1)])

    def Key(self, guild_id: int, user_id: int) -> str:
        return f"{guild_id}:{user_id}"

    # ---------------- counting ----------------
    async def Walked(self, guild_id: int, user_id: int, day: str):
        """Someone walked into the Plaza on `day` (the server's calendar day): counts once a day."""
        try:
            await self.stats.update_one({"_id": self.Key(guild_id, user_id), "plaza_last": {"$ne": day}},
                                        {"$set": {"plaza_last": day, "guild_id": guild_id, "user_id": user_id}, "$inc": {"plaza_days": 1}},
                                        upsert=True)
        except Exception:  # DuplicateKey: already counted today
            pass

    async def Progress(self, member, levels: dict, booster: bool) -> dict:
        """{medal: (value, tiers reached)} for the member. levels: the levels settings (its roles by XP)."""
        from core.city import avatar as AV

        G, U = member.guild.id, member.id
        K = self.Key(G, U)
        Db = self.db

        # every read at once: one round trip to the database instead of fifteen in a row
        (Lv, Card, Account, Recent, Joined, Won, Av, Plots, Fish, Cart, Ramen, Stats) = await asyncio.gather(
            Db["levels"].find_one({"_id": K}),
            Db["profile_cards"].find_one({"_id": K}, {"karma": 1}),
            Db[USERS].find_one({"guild_id": G, "user_id": U}, {"activity": 1, "casino": 1, "gacha": 1}),
            # gacha.pulls counts from the day medals arrived; eco_pulls keeps the last 90 days, so the older ones count too
            Db["eco_pulls"].count_documents({"guild_id": G, "user_id": U}),
            Db["events"].count_documents({"guild_id": G, "participants": U, "status": {"$ne": "draft"}}),
            Db["events"].count_documents({"guild_id": G, "winners.0": U}),
            Db["city_avatars"].find_one({"_id": K}, {"owned": 1}),
            Db["city_plots"].find({"guild_id": G, "user_id": U}, {"bought_at": 1}).to_list(length=None),
            Db["plaza_fishing"].find_one({"_id": K}, {"caught": 1}),
            Db["plaza_cart"].find_one({"_id": K}, {"best": 1}),
            Db["plaza_ramen"].find_one({"_id": K}, {"bowls": 1}),
            self.stats.find_one({"_id": K}))
        Lv, Card, Account, Av = Lv or {}, Card or {}, Account or {}, Av or {}
        Out = {}
        Out["charlatan"] = int(Lv.get("messages") or 0)
        Out["veterano"] = Days(getattr(member, "joined_at", None))

        Xp = int(Lv.get("xp") or 0)
        Roles = sorted(int(R.get("xp") or 0) for R in (levels or {}).get("roles") or [])
        Bronze = Roles[1] if len(Roles) > 1 else 500
        Silver = Roles[2] if len(Roles) > 2 else 5000
        # the top 10 is only asked when it could change something: the gold tier, once they have silver
        Top = bool(Xp) and Xp >= Silver and await Db["levels"].count_documents({"guild_id": G, "xp": {"$gt": Xp}}) < 10
        Esc = (Xp, (Xp >= Bronze, Xp >= Silver, Top))

        Out["querido"] = int(Card.get("karma") or 0)
        Out["madrugador"] = int((Account.get("activity") or {}).get("streak") or 0)
        Out["tahur"] = int((Account.get("casino") or {}).get("games") or 0)
        Out["coleccionista"] = max(int((Account.get("gacha") or {}).get("pulls") or 0), Recent)

        Fiesta = (Joined, (Joined >= 3, Joined >= 15, Won >= 3))

        Owned = {I for I in Av.get("owned") or [] if I in AV.ITEMS and AV.ITEMS[I][3] != "inicial"}
        Full = any(Items <= Owned for Items in Lines().values())
        Moda = (len(Owned), (len(Owned) >= 5, len(Owned) >= 15, Full))

        Since = min((P["bought_at"] for P in Plots if P.get("bought_at")), default=None)
        Out["vecino"] = Days(Since)

        Out["pescador"] = int((Fish or {}).get("caught") or 0)
        Out["maquinista"] = int((Cart or {}).get("best") or 0)
        Out["chef"] = int((Ramen or {}).get("bowls") or 0)
        Out["paseante"] = int((Stats or {}).get("plaza_days") or 0)

        Result = {Id: (V, Reached(BY_ID[Id], V)) for Id, V in Out.items()}
        T = Reached(BY_ID["escalador"], Esc[0], Esc[1])
        Result["escalador"] = (Esc[0], T, [Bronze, Silver, "Estar en el top 10 del ranking"][T] if T < 3 else None)
        T = Reached(BY_ID["fiestero"], Fiesta[0], Fiesta[1])
        Result["fiestero"] = (Fiesta[0], T, f"Ganar 3 eventos (llevas {Won})" if T == 2 else None)
        T = Reached(BY_ID["moda"], Moda[0], Moda[1])
        Result["moda"] = (Moda[0], T, "Tener todas las prendas de una línea" if T == 2 else None)
        Result["booster"] = (int(booster), 1 if booster else 0)
        return Result

    # ---------------- earning ----------------
    async def Check(self, member, levels: dict, booster: bool) -> dict:
        """Gives the member the tiers they reached and pays them. Returns {"doc", "progress", "new": [(medal, tier)]}."""
        G, U = member.guild.id, member.id
        K = self.Key(G, U)
        Progress, Doc = await asyncio.gather(self.Progress(member, levels, booster), self.col.find_one({"_id": K}))
        First = Doc is None
        if First:  # what they had before medals existed: no coins (see the top of this file)
            Tiers = {Id: P[1] for Id, P in Progress.items() if P[1]}
            Doc = {"_id": K, "guild_id": G, "user_id": U, "tiers": Tiers, "at": {Id: Now() for Id in Tiers},
                   "featured": [], "created_at": Now()}
            try:
                await self.col.insert_one(Doc)
                return {"doc": Doc, "progress": Progress, "new": []}
            except Exception:  # made at the same time elsewhere
                Doc = await self.col.find_one({"_id": K})
        New = []
        for Id, P in Progress.items():
            T = P[1]
            Had = int((Doc.get("tiers") or {}).get(Id) or 0)
            if T <= Had:
                continue
            Done = await self.col.update_one({"_id": K, "$or": [{f"tiers.{Id}": {"$exists": False}}, {f"tiers.{Id}": {"$lt": T}}]},
                                             {"$set": {f"tiers.{Id}": T, f"at.{Id}": Now()}})
            if not Done.modified_count:
                continue
            Coins = Reward(Id, Had, T)
            if Coins:
                await self.eco.Add(G, U, Coins, f"Medalla: {BY_ID[Id]['name']} ({TIER_NAMES[T - 1] if Id != 'booster' else 'Booster'})", ref=Id)
            New.append((Id, T))
            Doc.setdefault("tiers", {})[Id] = T
        return {"doc": Doc, "progress": Progress, "new": New}

    async def SetFeatured(self, member, ids: list, staff_roles: list[int] = ()) -> list[str]:
        """Up to FEATURED medals to show first: earned medal ids, or "staff:<role id>" for a staff medal they have."""
        Doc = await self.col.find_one({"_id": self.Key(member.guild.id, member.id)}) or {}
        Tiers = Doc.get("tiers") or {}
        Clean = []
        for I in ids or []:
            I = str(I)
            Ok = (I.startswith("staff:") and I[6:].isdigit() and int(I[6:]) in staff_roles) or \
                 (I in BY_ID and Tiers.get(I) and (I != "booster" or I in Tiers))
            if Ok and I not in Clean:
                Clean.append(I)
        if len(Clean) > FEATURED:
            raise ValueError(f"Puedes destacar {FEATURED} medallas como mucho.")
        await self.col.update_one({"_id": self.Key(member.guild.id, member.id)},
                                  {"$set": {"featured": Clean, "guild_id": member.guild.id, "user_id": member.id}}, upsert=True)
        return Clean


def Reward(medal: str, had: int, now: int) -> int:
    """Coins for going from tier `had` to `now`."""
    if medal == "booster":
        return REWARDS[2] if had == 0 and now else 0
    return sum(REWARDS[T] for T in range(had, now))


def Public(doc: dict, progress: dict, booster: bool) -> list[dict]:
    """Every medal for the profile: its tier (0 = not yet), progress to the next one and whether it's featured."""
    Tiers = (doc or {}).get("tiers") or {}
    Featured = (doc or {}).get("featured") or []
    Out = []
    for M in MEDALS:
        T = int(Tiers.get(M["id"]) or 0)
        if M["id"] == "booster":
            T = 1 if booster else 0  # shown only while boosting
        P = progress.get(M["id"]) or (0, 0)
        Value = int(P[0])
        Next = M["tiers"][T] if T < len(M["tiers"]) else None
        Goal = None
        if len(P) > 2 and P[2] is not None:  # a special rule: a number to reach, or what to do
            Next, Goal = (P[2], None) if isinstance(P[2], int) else (None, P[2])
        Out.append({"id": M["id"], "name": M["name"], "group": M["group"], "how": M["how"], "unit": M["unit"],
                    "tier": T, "tiers": len(M["tiers"]), "value": Value, "next": Next, "goal": Goal,
                    "featured": M["id"] in Featured})
    return Out
