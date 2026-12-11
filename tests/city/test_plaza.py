"""The Plaza: the map's walk grid, the mini avatars, and what the bot tells the live room about you."""

import io
import json
from pathlib import Path

from PIL import Image

from core.city import mini as MN
from core.city import plaza as P
from tests.city.test_city import Web

MAP = Path(__file__).resolve().parents[2] / "web" / "public" / "plaza" / "plaza.json"


def Data():
    return json.loads(MAP.read_text())


def test_the_map_files_are_up_to_date():
    # python -m core.city.plaza writes web/public/plaza: what's in git must match the generator
    P.Build()
    _, Fresh = P.Package()
    D = Data()
    assert D["size"] == [P.W, P.H] and D["cell"] == P.CELL
    assert Fresh["walk"] == D["walk"] and Fresh["doors"] == D["doors"] and Fresh["spawn"] == D["spawn"]


def test_you_can_walk_where_you_should():
    D = Data()
    for X, Y in D["spawn"]:
        assert P.Walkable(D, X, Y), ("spawn", X, Y)
    for Door in D["doors"]:
        assert P.Walkable(D, Door["x"] + Door["w"] // 2, Door["y"] + Door["h"] - 2), Door["label"]
    for X, Y in D["fishing"]:
        assert P.Walkable(D, X, Y), ("pier end", X, Y)
    # the water and the shop fronts are not
    assert not P.Walkable(D, 512, 630)
    assert not P.Walkable(D, 512, 100)


def test_doors_go_to_real_pages():
    Pages = {D["to"] for D in Data()["doors"]}
    assert Pages == {"/ciudad/avatar", "/casino", "/gacha", "/plaza/vias", "/plaza/ramen", "/plaza/te"}


def test_the_tea_house_is_a_room_you_can_walk_in():
    from core.city import tearoom as TR

    _, D = TR.Build()
    assert D["size"] == [480, 320] and {d["to"] for d in D["doors"]} == {"plaza", "npc:xiaoyue", "/plaza/sacos"}
    for x, y in D["spawn"]:
        assert P.Walkable(D, x, y)
    # in front of Xiao Yue's bar you can stand; behind it, only she can
    Bar = next(d for d in D["doors"] if d["to"] == "npc:xiaoyue")
    assert P.Walkable(D, Bar["x"] + Bar["w"] // 2, Bar["y"] + Bar["h"] - 4)
    assert not P.Walkable(D, D["npcs"][0]["x"], D["npcs"][0]["y"])
    # Atrapabolsas, in the corner on the right: you can stand at it
    Game = next(d for d in D["doors"] if d["to"] == "/plaza/sacos")
    assert P.Walkable(D, Game["x"] + Game["w"] // 2, Game["y"] + Game["h"] // 2)


def test_mini_sheet_is_four_directions_by_four_frames():
    client, _ = Web()
    Me = client.get("/api/plaza/me").json()
    assert Me["id"] == "1" and Me["name"] == "user1" and len(Me["v"]) == 10
    R = client.get(f"/api/plaza/mini/{Me['id']}.png")
    assert R.status_code == 200 and R.headers["content-type"] == "image/png"
    Img = Image.open(io.BytesIO(R.content))
    assert Img.size == (MN.W * 4, MN.H * 4) and Img.mode == "RGBA"


def test_the_version_changes_with_the_look():
    client, _ = Web()
    Before = client.get("/api/plaza/me").json()["v"]
    assert client.post("/api/city/avatar/look", json={"hair_color": "azul"}).status_code == 200
    assert client.get("/api/plaza/me").json()["v"] != Before


def test_mini_of_someone_else_and_of_nobody():
    client, _ = Web()
    assert client.get("/api/plaza/mini/2.png").status_code == 200
    assert client.get("/api/plaza/mini/999.png").status_code == 404
    assert client.get("/api/plaza/mini/abc.png").status_code in (404, 422)


def test_the_plaza_needs_a_login():
    client, _ = Web()
    client.cookies.clear()
    assert client.get("/api/plaza/me").status_code == 401
