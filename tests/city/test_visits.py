"""Visiting houses: who is inside, open / friends / closed, sending someone away, and the record player."""

from core.city import avatar as AV
from core.city import visits as VS
from tests.city.test_city import Rich, Web


def House():
    """Member 1 lives in guomao-1; member 2 and 3 can visit."""
    One, db = Web()
    Rich(db, 1)
    assert One.post("/api/city/buy", json={"plot": "guomao-1"}).status_code == 200
    Two, _ = Web(2, share=One)
    Three, _ = Web(3, share=One)
    return One, Two, Three


def test_youtube_links():
    for L in ["https://www.youtube.com/watch?v=dQw4w9WgXcQ", "https://youtu.be/dQw4w9WgXcQ?t=3", "dQw4w9WgXcQ",
              "https://www.youtube.com/shorts/dQw4w9WgXcQ", "https://music.youtube.com/watch?v=dQw4w9WgXcQ&list=x",
              "https://m.youtube.com/watch?feature=share&v=dQw4w9WgXcQ"]:
        assert VS.VideoId(L) == "dQw4w9WgXcQ", L
    assert VS.VideoId("https://vimeo.com/123") is None and VS.VideoId("") is None


def test_visitors_show_up_with_their_avatar_and_leave():
    One, Two, Three = House()
    H = Two.get("/api/city/home/guomao-1").json()
    assert [V["id"] for V in H["visitors"]] == ["2"] and not H["mine"] and H["privacy"] == "abierta"  # you're in
    H = Three.get("/api/city/home/guomao-1").json()
    assert [V["id"] for V in H["visitors"]] == ["2", "3"]
    Two.get("/api/city/avatar")  # now 2 has an avatar
    Me = One.post("/api/city/visit/guomao-1/here", json={}).json()
    assert [V["id"] for V in Me["visitors"]] == ["2", "3"] and "2" in Me["looks"]
    Two.post("/api/city/visit/guomao-1/leave", json={})
    assert [V["id"] for V in One.post("/api/city/visit/guomao-1/here", json={}).json()["visitors"]] == ["3"]
    # going to another house takes you out of this one
    Rich(One.db_, 2)
    Two.post("/api/city/buy", json={"plot": "guomao-2"})
    Three.get("/api/city/home/guomao-2")
    assert One.post("/api/city/visit/guomao-1/here", json={}).json()["visitors"] == []


def test_privacy_friends_and_kick():
    One, Two, Three = House()
    Two.get("/api/city/home/guomao-1")
    assert Two.post("/api/city/visit/guomao-1/privacy", json={"privacy": "cerrada"}).status_code == 403  # not theirs
    assert One.post("/api/city/visit/guomao-1/privacy", json={"privacy": "nada"}).status_code == 400
    assert One.post("/api/city/visit/guomao-1/friend", json={"user": "2", "on": True}).json()["friends"] == ["2"]
    assert One.post("/api/city/visit/guomao-1/privacy", json={"privacy": "amigos"}).status_code == 200
    assert Two.get("/api/city/home/guomao-1").status_code == 200
    R = Three.get("/api/city/home/guomao-1")
    assert R.status_code == 403 and "amigos" in R.json()["error"]
    assert One.get("/api/city/home/guomao-1").json()["friends"] == ["2"]
    One.post("/api/city/visit/guomao-1/privacy", json={"privacy": "cerrada"})
    assert Two.get("/api/city/home/guomao-1").status_code == 403  # closing it sends everyone out
    assert One.post("/api/city/visit/guomao-1/here", json={}).json()["visitors"] == []
    # kicked: out for an hour, even when the house is open again
    One.post("/api/city/visit/guomao-1/privacy", json={"privacy": "abierta"})
    Three.get("/api/city/home/guomao-1")
    assert One.post("/api/city/visit/guomao-1/kick", json={"user": "3"}).json()["kicked"] == "3"
    R = Three.post("/api/city/visit/guomao-1/here", json={})
    assert R.status_code == 403 and "60 min" in R.json()["error"]
    assert One.post("/api/city/visit/guomao-1/kick", json={"user": "1"}).status_code == 400
    assert Two.get("/api/city/home/guomao-1").status_code == 200


def test_record_player_playlist():
    One, Two, _ = House()
    H = One.get("/api/city/home/guomao-1").json()
    assert not H["jukebox"] and H["playlist"] == []
    assert any(C["id"] == "tocadiscos" for C in H["catalog"])
    Item = One.post("/api/city/home/guomao-1/buy", json={"item": "tocadiscos"}).json()["item"]
    assert One.post("/api/city/home/guomao-1/place", json={"id": Item["id"], "x": 1, "y": 1, "rot": 0}).status_code == 200
    Links = ["https://youtu.be/dQw4w9WgXcQ", "", "https://www.youtube.com/watch?v=9bZkp7q19f0", "dQw4w9WgXcQ"]
    P = One.post("/api/city/visit/guomao-1/playlist", json={"links": Links}).json()["playlist"]
    assert P == [{"id": "dQw4w9WgXcQ", "title": "Canción dQw4w9WgXcQ"}, {"id": "9bZkp7q19f0", "title": "Canción 9bZkp7q19f0"}]
    H = Two.get("/api/city/home/guomao-1").json()
    assert H["jukebox"] and [S["id"] for S in H["playlist"]] == ["dQw4w9WgXcQ", "9bZkp7q19f0"]
    assert One.post("/api/city/visit/guomao-1/playlist", json={"links": ["https://vimeo.com/1"]}).status_code == 400
    Many = [f"https://youtu.be/{i:011d}" for i in range(11)]
    assert One.post("/api/city/visit/guomao-1/playlist", json={"links": Many}).status_code == 400
    assert Two.post("/api/city/visit/guomao-1/playlist", json={"links": []}).status_code == 403


def test_more_hairstyles():
    assert len(AV.HAIR) >= 16 and {"corto", "largo", "afro", "rapado", "trenza", "chongos"} <= set(AV.HAIR)


def test_the_palace_counts_as_a_house_and_the_emperor_can_still_buy():
    from core.city import home as HM

    assert HM.Special({"emperor": 1, "council": [None, 1]}, 1) == ["palacio", "consejo-2"]
    assert HM.Special({"emperor": 2}, 1) == []
