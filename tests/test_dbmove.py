import mongomock

from core import dbmove as migrate


def test_copies_everything_once_then_uses_the_new_url(monkeypatch):
    monkeypatch.setattr(migrate.time, "sleep", lambda s: None)
    Old, New = mongomock.MongoClient(), mongomock.MongoClient()
    Old["astro"]["Tickets"].insert_many([{"_id": i, "ChannelID": i} for i in range(2500)])
    Old["astro"]["Config"].insert_one({"_id": 1, "x": "y"})
    Old["astro"]["Tickets"].create_index("ChannelID")
    New["astro"]["Config"].insert_one({"_id": 99, "stale": True})  # leftovers get replaced
    Clients = {"old": Old, "new": New}
    Factory = lambda url, **k: Clients[url]
    assert migrate.Resolve("old", "new", "astro", Factory) == "new"
    assert New["astro"]["Tickets"].count_documents({}) == 2500 and list(New["astro"]["Config"].find()) == [{"_id": 1, "x": "y"}]
    assert any(I["key"] == {"ChannelID": 1} for I in New["astro"]["Tickets"].list_indexes())
    Marker = New["astro"][migrate.MARKER].find_one({"_id": "done"})
    assert Marker["ok"] and Marker["documents"] == 2501
    # second start: no copy again, the old one isn't even needed
    Clients["old"] = None
    assert migrate.Resolve("old", "new", "astro", Factory) == "new"


def test_any_failure_keeps_the_old_database():
    class Broken:
        def __getitem__(self, name):
            raise RuntimeError("SSL handshake failed")

    New = mongomock.MongoClient()
    Factory = lambda url, **k: New if url == "new" else Broken()
    assert migrate.Resolve("old", "new", "astro", Factory) == "old"
    assert migrate.Resolve("old", None, "astro", Factory) == "old"
    assert New["astro"][migrate.MARKER].find_one({"_id": "done"}) is None


def test_gives_up_when_it_takes_too_long(monkeypatch):
    monkeypatch.setattr(migrate.time, "sleep", lambda s: None)
    Clock = iter(range(0, 10**6, 400))  # every call to time() moves 400 s on
    monkeypatch.setattr(migrate.time, "time", lambda: next(Clock))
    Old, New = mongomock.MongoClient(), mongomock.MongoClient()
    for N in ("a", "b", "c", "d"):
        Old["astro"][N].insert_one({"_id": 1})
    assert migrate.Resolve("old", "new", "astro", lambda url, **k: {"old": Old, "new": New}[url]) == "old"
    assert New["astro"][migrate.MARKER].find_one({"_id": "done"}) is None
