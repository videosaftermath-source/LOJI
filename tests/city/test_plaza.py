"""The Plaza: the map's walk grid, the mini avatars, and what the bot tells the live room about you."""

import io
import re
import json
from pathlib import Path

import numpy as np
from PIL import Image

from core.city import mini as MN
from core.city import plaza as P
from core.city import plaza_art as PA
from tests.city.test_city import Web

MAP = Path(__file__).resolve().parents[2] / "web" / "public" / "plaza" / "plaza.json"


def Data():
    return json.loads(MAP.read_text())


def test_the_map_files_are_up_to_date():
    # python -m core.city.plaza_art writes web/public/plaza and web/public/plaza/navidad: what's in git must match
    for Name, Out in PA.VARIANTS.items():
        Sheets, Fresh = PA.Package(Name)
        D = json.loads((Path(Out) / "plaza.json").read_text())
        assert D == Fresh, Name
        for File, Im in Sheets.items():
            On = Image.open(Path(Out) / f"{File}.png")
            assert On.size == Im.size and np.array_equal(np.array(On.convert("RGBA")), np.array(Im.convert("RGBA"))), (Name, File)


def test_the_props_are_cut_from_the_picture():
    # every pixel of a prop is the pixel of the picture under it, so nothing shows a seam
    for Name in PA.VARIANTS:
        Sheets, D = PA.Package(Name)
        for When in ("day", "night"):
            G = np.array(Sheets[f"ground_{When}"].convert("RGBA"))
            S = np.array(Sheets[f"props_{When}"])
            for Pr in D["props"]:
                Cut = S[Pr["sy"]:Pr["sy"] + Pr["h"], Pr["sx"]:Pr["sx"] + Pr["w"]]
                Under = G[Pr["y"]:Pr["y"] + Pr["h"], Pr["x"]:Pr["x"] + Pr["w"]]
                On = Cut[..., 3] > 0
                assert On.any() and np.array_equal(Cut[On][:, :3], Under[On][:, :3]), (Name, When, Pr)


def test_you_can_walk_where_you_should():
    for Name, Out in PA.VARIANTS.items():
        D = json.loads((Path(Out) / "plaza.json").read_text())
        assert D["size"] == [1024, 576]
        for X, Y in D["spawn"]:
            assert P.Walkable(D, X, Y), (Name, "spawn", X, Y)
        for Door in D["doors"]:
            assert P.Walkable(D, Door["x"] + Door["w"] // 2, Door["y"] + Door["h"] - 2), (Name, Door["label"])
        for X, Y in D["fishing"]:
            assert P.Walkable(D, X, Y), (Name, "pier end", X, Y)
        # the water, the shop fronts and the middle of the fountain (or the tree) are not
        assert not P.Walkable(D, 512, 560) and not P.Walkable(D, 200, 520)
        assert not P.Walkable(D, 512, 120) and not P.Walkable(D, 900, 200)
        assert not P.Walkable(D, 512, 290)
        # the square and the boardwalk join by their stairs
        assert P.Walkable(D, 193, 360) and P.Walkable(D, 522, 360) and P.Walkable(D, 865, 360)


def test_the_live_room_knows_the_map():
    # the Worker clamps positions to the map and puts people where the map says
    Js = (Path(__file__).resolve().parents[2] / "web" / "worker" / "plaza.js").read_text()
    assert "const SIZE = [1024, 576];" in Js
    Spawn = re.search(r"const SPAWN = (\[.*?\]\]);", Js).group(1)
    assert json.loads(Spawn) == PA.SPAWN


def test_doors_go_to_real_pages():
    for Out in PA.VARIANTS.values():
        Pages = {D["to"] for D in json.loads((Path(Out) / "plaza.json").read_text())["doors"]}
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
