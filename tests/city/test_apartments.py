"""The apartments of the Torres Jingshan: one per member, besides the house, with their own rooms."""

from core.city import home as HM
from core.city import plan as P
from core.city import rules as R
from core.city.service import Name
from tests.city.test_city import Member, Rich, Sections, Web, Who


def test_seven_towers_of_ten_apartments_and_a_penthouse():
    Units = P.Units()
    assert len(Units) == 7 * 11 and len(P.Plots()) == 316  # the ground keeps its plots
    assert Name(P.Plot("torre2-7")) == "Torre 2 · Apto 7" and Name(P.Plot("torre7-penthouse")) == "Penthouse de la Torre 7"
    assert not P.OnMap("torre1-1") and P.OnMap("guomao-1")
    assert R.Price({}, "torres") == 1000 and R.Price({}, "penthouses") == 8000 and R.Rent({}, "torres") == 500


def test_one_apartment_each_besides_the_house():
    Someone = Who(Member(2), Sections())
    Home = [{"barrio": "xicheng"}]
    assert R.CanBuy("torre1-1", Home, Someone, {})[1] is None
    assert R.CanBuy("torre3-penthouse", Home + [{"barrio": "torres"}], Someone, {})[1].startswith("Ya tienes apartamento")
    Booster = Who(Member(1, booster=True), Sections())
    assert R.CanBuy("torre1-2", Home + [{"barrio": "gulou"}, {"barrio": "torres"}], Booster, {})[1].startswith("Ya tienes apartamento")


def test_apartments_have_their_rooms_and_no_levels():
    assert HM.Kind("torre1-3") == "piso" and HM.Kind("torre1-penthouse") == "penthouse"
    assert HM.UpgradePrice({}, "torres", 1) is None and HM.UpgradePrice({}, "penthouses", 1) is None


def test_website_buy_an_apartment_and_go_in():
    client, db = Web()
    Rich(db, 1)
    D = client.get("/api/city").json()
    assert len(D["units"]) == 77 and not D["me"]["has_flat"]
    assert client.post("/api/city/buy", json={"plot": "guomao-1"}).status_code == 200
    R_ = client.post("/api/city/buy", json={"plot": "torre4-penthouse"})
    assert R_.status_code == 200, R_.text
    assert R_.json()["name"] == "Penthouse de la Torre 4" and R_.json()["price"] == 8000
    D = client.get("/api/city").json()
    Mine = next(U for U in D["units"] if U["id"] == "torre4-penthouse")
    assert Mine["mine"] and D["me"]["has_flat"] and D["me"]["has_home"]
    assert client.post("/api/city/buy", json={"plot": "torre4-1"}).status_code == 403
    H = client.get("/api/city/home/torre4-penthouse").json()
    assert H["kind"] == "penthouse" and H["room"]["w"] == 13 and H["upgrade"] is None and H["mine"]
    assert client.get("/api/me").json()["house"]["id"] == "guomao-1"  # the profile shows the house
