"""
One-time database move (old Atlas cluster -> new one), done at startup before the bot connects to Discord.

If NEW_MONGO_URL is set:
  - the new database already has the "done" marker  -> use NEW_MONGO_URL;
  - otherwise copy every collection (documents + indexes) from MONGO_URL, check the counts match, write the
    marker and use NEW_MONGO_URL;
  - anything goes wrong                              -> keep using MONGO_URL (nothing is lost: the old
    database is only read, never changed).

Once it says "done", the old cluster can be kept as a backup; MONGO_URL in .env can be swapped later.
"""

import time

from pymongo import MongoClient

MARKER = "_migration"
DEADLINE = 600  # seconds: past this, give up and start on the old database
BATCH = 1000
TRIES = 4


def Say(text: str):
    print(f"[🗄️ migración] {text}", flush=True)


class TooSlow(Exception):
    pass


def Copy(src, dst, name: str, deadline: float | None = None) -> int:
    """Copy one collection (dropping whatever the target had). Returns how many documents it holds."""
    for Try in range(1, TRIES + 1):
        if deadline and time.time() > deadline:
            raise TooSlow(f"la copia pasó de {DEADLINE // 60} min")
        try:
            dst.drop_collection(name)
            Target = dst[name]
            Batch = []
            for Doc in src[name].find({}, batch_size=BATCH):
                Batch.append(Doc)
                if len(Batch) >= BATCH:
                    Target.insert_many(Batch, ordered=False)
                    Batch = []
            if Batch:
                Target.insert_many(Batch, ordered=False)
            for Index in src[name].list_indexes():
                Keys = list(Index["key"].items())
                if Index["name"] == "_id_":
                    continue
                Options = {K: V for K, V in Index.items() if K not in ("key", "v", "ns")}
                Target.create_index(Keys, **Options)
            Old, New = src[name].count_documents({}), Target.count_documents({})
            if Old != New:
                raise RuntimeError(f"{name}: {Old} en la vieja y {New} en la nueva")
            return New
        except Exception as e:
            Say(f"{name}: intento {Try}/{TRIES} falló ({e!r})")
            time.sleep(min(30, 5 * Try))
    raise RuntimeError(f"no se pudo copiar {name}")


def Migrate(old_client, new_client, db_name: str) -> dict:
    src, dst = old_client[db_name], new_client[db_name]
    Names = sorted(N for N in src.list_collection_names() if not N.startswith("system.") and N != MARKER)
    Say(f"copiando {len(Names)} colecciones de '{db_name}'…")
    Counts, Start = {}, time.time()
    for I, N in enumerate(Names, 1):
        if time.time() - Start > DEADLINE:
            raise TooSlow(f"la copia pasó de {DEADLINE // 60} min")
        Counts[N] = Copy(src, dst, N, Start + DEADLINE)
        Say(f"[{I}/{len(Names)}] {N}: {Counts[N]} documentos")
    dst[MARKER].replace_one({"_id": "done"}, {"_id": "done", "ok": True, "at": time.time(), "collections": len(Counts),
                                              "documents": sum(Counts.values()), "seconds": round(time.time() - Start)}, upsert=True)
    Say(f"✅ copia terminada: {len(Counts)} colecciones, {sum(Counts.values())} documentos en {round(time.time() - Start)} s")
    return Counts


def Resolve(old_url: str, new_url: str | None, db_name: str, client_factory=MongoClient) -> str:
    """Which URL the bot should use."""
    if not new_url:
        return old_url
    try:
        New = client_factory(new_url, serverSelectionTimeoutMS=20000)
        if (New[db_name][MARKER].find_one({"_id": "done"}) or {}).get("ok"):
            Say("la base nueva ya está lista: usando NEW_MONGO_URL")
            return new_url
        Old = client_factory(old_url, readPreference="primaryPreferred", serverSelectionTimeoutMS=20000, connectTimeoutMS=20000, socketTimeoutMS=60000)
        Migrate(Old, New, db_name)
        return new_url
    except Exception as e:
        Say(f"⚠️ no se pudo migrar ({e!r}): sigo con la base vieja")
        return old_url
