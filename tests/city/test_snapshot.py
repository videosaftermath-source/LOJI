"""/casa's picture, and pieces always facing the viewer."""

import io
import random

from PIL import Image

from core.city import avatar as AV
from core.city import home as HM
from core.city import snapshot as SN


def test_a_house_picture_with_its_people():
    Items = [{"item": "cama", "x": 0, "y": 0, "rot": 1}, {"item": "alfombra-azul", "x": 2, "y": 2, "rot": 0},
             {"item": "tele", "x": 5, "y": 0, "rot": 3}, {"item": "cuadro", "x": 1, "y": 0, "rot": "y"},
             {"item": "nada", "x": 1, "y": 1, "rot": 0}]
    Looks = [AV.Starter(random.Random(i)) for i in range(3)] + [{"body": "z"}]  # a broken look is left out
    for Night in (False, True):
        I = Image.open(io.BytesIO(SN.Draw("nivel2", Items, Looks, Night)))
        assert I.width > 800 and I.height > 500


def test_people_keep_away_from_furniture_and_mirror_each_other():
    Items = [{"item": "cama", "x": 0, "y": 0, "rot": 0}]  # 2 x 3 in a corner
    Spots = SN.Spots(9, 8, Items, 2)
    assert len(set(Spots)) == 2
    for x, y in Spots:
        assert not (x <= 2 and y <= 3)  # not on the bed nor touching it
    (a, b), (c, d) = Spots
    assert abs((a + b) - (c + d)) <= 1 and abs((a - b) + (c - d)) <= 1  # either side of the middle (half a tile off in odd rooms)
    assert len(SN.Spots(2, 2, [{"item": "mesa", "x": 0, "y": 0, "rot": 0}], 5)) == 5


def test_pieces_turned_to_their_back_face_the_viewer():
    assert HM.Public({"_id": "a", "item": "tele", "x": 1, "y": 1, "rot": 3})["rot"] == 1
    assert HM.Public({"_id": "a", "item": "cuadro", "x": 1, "y": 0, "rot": "y"})["rot"] == "y"
