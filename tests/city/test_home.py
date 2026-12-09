"""Inside the houses: rooms, levels, furniture and the Cuadro (core/city/home.py and the website routes)."""

import io
import json
import os

from PIL import Image

from core.city import furniture as F
from core.city import home as HM
from core.city import rules as R
from core.city.home import Homes
from core.city.service import Who
from core.economy.service import EconomyService
from tests.city.test_city import G, Balance, Member, Rich, Run, Sections, Web
from tests.economy.fakes import DB


def Setup(balance=50_000):
    db = DB()
    eco = EconomyService(db)
    from core.city.service import City

    C = City(db, eco)
    H = Homes(db, eco)
    Rich(db, 1, balance)
    Run(C.Buy(Member(1), "xicheng-1", Who(Member(1), Sections()), {}))  # 3.000
    return db, C, H


# ---------------- rules ----------------
def test_rooms_by_home_and_level():
    assert HM.Kind("xicheng-1") == "nivel1" and HM.Kind("xicheng-1", 3) == "nivel3" and HM.Kind("hutongs-2", 2) == "nivel2"
    assert HM.Kind("gulou-1", 3) == "neon" and HM.Kind("sanlitun-1") == "neon"
    assert HM.Kind("palacio") == "palacio" and HM.Kind("consejo-3") == "consejo"
    assert HM.UpgradePrice({}, "xicheng", 1) == 3000 and HM.UpgradePrice({}, "xicheng", 2) == 6000
    assert HM.UpgradePrice({}, "xicheng", 3) is None and HM.UpgradePrice({}, "gulou", 1) is None


def test_pieces_need_room_and_cant_overlap():
    Bed = {"item": "cama", "x": 0, "y": 0, "rot": 0}
    assert HM.Fits("nivel1", "cama", 0, 0, 0, []) is None
    assert HM.Fits("nivel1", "cama", 5, 0, 0, []) == "No cabe ahí."  # 2 wide from tile 5 of 6
    assert HM.Fits("nivel1", "cama", 3, 0, 1, []) is None  # turned it is 3 x 2
    assert HM.Fits("nivel1", "silla", 1, 2, 0, [Bed]) == "Choca con otro mueble."
    assert HM.Fits("nivel1", "alfombra-roja", 0, 0, 0, [Bed]) is None  # rugs go under furniture
    assert HM.Fits("nivel1", "cuadro", 0, 0, "x", [Bed]) is None  # walls are their own place
    assert HM.Fits("nivel1", "cuadro", 2, 0, "y", []) == "Ahí hay una ventana."
    assert HM.Fits("nivel1", "cuadro", 5, 0, "x", []) == "No cabe en esa pared."
    assert HM.Fits("nivel1", "cuadro", 0, 0, 2, []) == "Los cuadros van en una pared."
    assert HM.Fits("nivel1", "cuadro", 1, 0, "x", [{"item": "cuadro", "x": 0, "y": 0, "rot": "x"}]) == "Choca con otro mueble."


def test_the_atlas_has_every_room_and_piece():
    with open(os.path.join(F.OUT, "atlas.json")) as f:
        Names = json.load(f)["sprites"]
    assert all(f"room:{K}" in Names for K in F.ROOMS)
    for Id, (_, Price, Kind, _, _) in F.CATALOG.items():
        assert 500 <= Price <= 2500
        assert all(f"item:{Id}:{r}" in Names for r in (("x", "y") if Kind == "wall" else range(2)))  # 2 and 3 would show its back
    assert F.CATALOG["cuadro"][1] == 2500


# ---------------- service ----------------
def test_buy_place_move_store():
    db, C, H = Setup()
    Out = Run(H.Buy(G, 1, "cama", {}))
    assert Out["balance"] == 50_000 - 3000 - 1200 and Out["item"]["x"] is None
    Id = Out["item"]["id"]
    assert [I["id"] for I in Run(H.Storage(G, 1))] == [Id]
    Run(H.Place(G, 1, Id, "xicheng-1", 0, 0, 0, {}))
    Room = Run(H.Open(G, "xicheng-1", {}))
    assert Room["kind"] == "nivel1" and Room["owner"] == 1 and Room["items"][0]["x"] == 0 and Run(H.Storage(G, 1)) == []
    Chair = Run(H.Buy(G, 1, "silla", {}))["item"]["id"]
    try:
        Run(H.Place(G, 1, Chair, "xicheng-1", 1, 1, 0, {}))
        assert False
    except R.CityError as e:
        assert e.status == 409
    Run(H.Place(G, 1, Id, "xicheng-1", 3, 0, 1, {}))  # move and turn the bed
    Run(H.Place(G, 1, Chair, "xicheng-1", 1, 1, 0, {}))  # now there's room
    Run(H.Store(G, 1, Id))
    assert len(Run(H.Open(G, "xicheng-1", {}))["items"]) == 1


def test_only_the_owner_decorates():
    db, C, H = Setup()
    Rich(db, 2)
    Id = Run(H.Buy(G, 2, "silla", {}))["item"]["id"]
    for Call in (lambda: H.Place(G, 2, Id, "xicheng-1", 0, 0, 0, {}), lambda: H.Upgrade(G, 2, "xicheng-1", {})):
        try:
            Run(Call())
            assert False
        except R.CityError as e:
            assert e.status == 403
    Mine = Run(H.Buy(G, 1, "silla", {}))["item"]["id"]
    try:
        Run(H.Store(G, 2, Mine))  # someone else's furniture
        assert False
    except R.CityError as e:
        assert e.status == 404


def test_levels_cost_more_each_time_and_keep_the_rent():
    db, C, H = Setup()
    assert Run(H.Upgrade(G, 1, "xicheng-1", {}))["kind"] == "nivel2"
    assert Run(H.Upgrade(G, 1, "xicheng-1", {}))["kind"] == "nivel3"
    assert Balance(db, 1) == 50_000 - 3000 - 3000 - 6000
    try:
        Run(H.Upgrade(G, 1, "xicheng-1", {}))
        assert False
    except R.CityError as e:
        assert "máximo" in str(e)
    assert R.Rent({}, "xicheng") == 1500  # same rent at every level


def test_an_upgrade_you_cant_pay_changes_nothing():
    db, C, H = Setup(balance=4000)  # 1.000 left after the plot
    try:
        Run(H.Upgrade(G, 1, "xicheng-1", {}))
        assert False
    except R.CityError as e:
        assert e.status == 402
    assert Run(H.Open(G, "xicheng-1", {}))["level"] == 1 and Balance(db, 1) == 1000


def test_leaving_the_plot_puts_the_furniture_away():
    db, C, H = Setup()
    Id = Run(H.Buy(G, 1, "planta", {}))["item"]["id"]
    Run(H.Place(G, 1, Id, "xicheng-1", 2, 2, 0, {}))
    Run(C.Leave(Member(1), "xicheng-1", {}))
    assert [I["id"] for I in Run(H.Storage(G, 1))] == [Id]


def test_palace_and_council_belong_to_who_the_admins_chose():
    db, C, H = Setup()
    S = {"emperor": 1, "council": [None, 2, None, None, None]}
    assert Run(H.Owner(G, "palacio", S))[0] == 1 and Run(H.Owner(G, "consejo-2", S))[0] == 2
    assert Run(H.Owner(G, "consejo-1", S))[0] is None
    Id = Run(H.Buy(G, 1, "trono", {}))["item"]["id"]
    Run(H.Place(G, 1, Id, "palacio", 6, 0, 0, S))
    assert Run(H.Open(G, "palacio", S))["kind"] == "palacio"
    try:
        Run(H.Owner(G, "xicheng-2", S))  # nobody lives there
        assert False
    except R.CityError as e:
        assert e.status == 404


# ---------------- website ----------------
class FakePictures:
    def __init__(self):
        self.posted, self.deleted = [], []

    async def Upload(self, guild_id, member, data, content_type, settings):
        self.posted.append(data)
        return 77, len(self.posted)

    async def Url(self, channel, message):
        return f"https://cdn.discordapp.test/{channel}/{message}.png"

    async def Delete(self, channel, message):
        self.deleted.append(message)


def Png():
    B = io.BytesIO()
    Image.new("RGB", (4, 4), (200, 0, 0)).save(B, "PNG")
    return B.getvalue()


def test_website_house_flow():
    client, db = Web()
    Rich(db, 1)
    assert client.post("/api/city/buy", json={"plot": "fengtai-4"}).status_code == 200
    D = client.get("/api/city/home/fengtai-4").json()
    assert D["mine"] and D["kind"] == "nivel1" and D["items"] == [] and D["storage"] == []
    assert D["upgrade"] == {"level": 2, "price": 3000, "name": "Casa"} and len(D["catalog"]) == len(F.CATALOG)
    Item = client.post("/api/city/home/fengtai-4/buy", json={"item": "cuadro"}).json()["item"]
    assert client.post("/api/city/home/fengtai-4/place", json={"id": Item["id"], "x": 0, "y": 0, "rot": "x"}).status_code == 200
    assert client.post("/api/city/home/fengtai-4/place", json={"id": Item["id"], "x": 9, "y": 0, "rot": "x"}).status_code == 409
    assert client.post("/api/city/home/fengtai-4/upgrade", json={}).json()["kind"] == "nivel2"
    assert client.get("/api/city/home/fengtai-4").json()["items"][0]["picture"] is False
    assert client.get("/api/city/home/xicheng-9").status_code == 404  # nobody lives there


def test_website_visitors_see_the_house_but_not_the_shop():
    client, db = Web(user_id=2)
    Rich(db, 1)
    Run(client.city.city.Buy(Member(1), "fengtai-4", Who(Member(1), Sections()), {}))
    D = client.get("/api/city/home/fengtai-4").json()
    assert D["mine"] is False and D["owner"]["name"] == "user1" and "catalog" not in D and "storage" not in D
    assert client.post("/api/city/home/fengtai-4/upgrade", json={}).status_code == 403


def test_website_cuadro_upload_goes_to_discord():
    client, db = Web()
    Rich(db, 1)
    client.post("/api/city/buy", json={"plot": "fengtai-4"})
    Item = client.post("/api/city/home/fengtai-4/buy", json={"item": "cuadro"}).json()["item"]
    Pics = FakePictures()
    client.city.pictures = Pics
    R1 = client.post(f"/api/city/picture/{Item['id']}", content=b"not an image", headers={"content-type": "text/plain"})
    assert R1.status_code == 415
    assert client.post(f"/api/city/picture/{Item['id']}", content=Png(), headers={"content-type": "image/png"}).status_code == 200
    assert client.post(f"/api/city/picture/{Item['id']}", content=Png(), headers={"content-type": "image/png"}).status_code == 200
    assert Pics.deleted == [1]  # the old picture goes away
    Got = client.get(f"/api/city/picture/{Item['id']}", follow_redirects=False)
    assert Got.status_code == 302 and Got.headers["location"].endswith("/77/2.png")
    Chair = client.post("/api/city/home/fengtai-4/buy", json={"item": "silla"}).json()["item"]
    assert client.post(f"/api/city/picture/{Chair['id']}", content=Png(), headers={"content-type": "image/png"}).status_code == 400


def test_the_palace_comes_furnished_once():
    db, C, H = Setup()
    Placed = []
    for I, x, y, r in HM.PALACE:  # the layout itself follows the rules
        assert HM.Fits("palacio", I, x, y, r, Placed) is None, I
        Placed.append({"item": I, "x": x, "y": y, "rot": r})
    S = {"emperor": 1}
    Room = Run(H.Open(G, "palacio", S))
    assert len(Room["items"]) == len(HM.PALACE)
    Stored = {I["item"] for I in Run(H.Storage(G, 1))}
    assert Stored == {I for I in F.CATALOG} - {I for I, *_ in HM.PALACE}
    Run(H.Open(G, "palacio", S))
    assert len(Run(H.Open(G, "palacio", S))["items"]) == len(HM.PALACE)  # given only once
    Rich(db, 2)
    New = Run(H.Open(G, "palacio", {"emperor": 2}))  # a new Emperor: the old one's things go back to their storage
    assert all(I["id"] not in {P_["id"] for P_ in Room["items"]} for I in New["items"]) and len(New["items"]) == len(HM.PALACE)
    assert len(Run(H.Storage(G, 1))) == len(HM.PALACE) + len(Stored)  # the old Emperor keeps everything


# ---------------- selling back to LOJI ----------------
def test_furniture_sells_back_at_90_minus_tax():
    db, C, H = Setup()
    Bed = Run(H.Buy(G, 1, "cama", {}))["item"]["id"]  # 1.200
    Run(H.Place(G, 1, Bed, "xicheng-1", 0, 0, 0, {}))  # placed pieces can be sold too
    Out = Run(H.Sell(G, 1, Bed))
    assert Out["paid"] == 1047 and Out["tax"] == 33 and Out["balance"] == 50_000 - 3000 - 1200 + 1047
    assert db.db[R.ITEMS].count_documents({}) == 0
    try:
        Run(H.Sell(G, 1, Bed))
        assert False
    except R.CityError as e:
        assert e.status == 404
    db.db[R.ITEMS].insert_one({"_id": "gift", "guild_id": G, "user_id": 1, "item": "cama", "home": None, "price": 0, "gift": "palacio"})
    try:
        Run(H.Sell(G, 1, "gift"))
        assert False
    except R.CityError as e:
        assert e.status == 400


def test_leaving_counts_the_house_upgrades():
    db, C, H = Setup()
    Run(H.Upgrade(G, 1, "xicheng-1", {}))  # +3.000
    Out = Run(C.Leave(Member(1), "xicheng-1", {}))
    assert Out["refund"] == R.SellBack(6000)[0] == 5238


def test_website_sells_a_piece():
    client, db = Web()
    Rich(db, 1)
    client.post("/api/city/buy", json={"plot": "xicheng-1"})
    Bed = client.post("/api/city/home/xicheng-1/buy", json={"item": "cama"}).json()["item"]["id"]
    R_ = client.post("/api/city/home/xicheng-1/sell", json={"id": Bed})
    assert R_.status_code == 200, R_.text
    assert R_.json()["paid"] == 1047
