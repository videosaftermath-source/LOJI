import io

from PIL import Image

from core import xmas as X
from core import xmas_picture as XP

COLORS = {K: H for K, (_, H) in X.GIFT_COLORS.items()}


def test_same_numbers_as_the_website():
    # draw.js: hash("arbolito:1") and the first numbers of rand() from it
    assert XP.Hash("arbolito:1") == 2259029254
    r = XP.Rand(XP.Hash("arbolito:1"))
    assert [round(r(), 6) for _ in range(3)] == [0.263798, 0.784385, 0.597612]


def test_a_tree_with_every_kind_of_gift():
    Gifts = [{"box": {"shape": S, "wrap": W, "color": C}, "opened": i == 2}
             for i, (S, W, C) in enumerate(zip(X.SHAPES, list(X.WRAPS) * 2, X.GIFT_COLORS))]
    for Tree in [None, {"color": "blanco", "topper": "rosa", "lights": "colores", "balls": "mezcla"},
                 {"color": "verde", "topper": "plata", "lights": "sin", "balls": "sin"}]:
        Png = XP.Draw(Tree, Gifts, 916, COLORS, scale=2)
        assert Image.open(io.BytesIO(Png)).size == (XP.W * 2, XP.H * 2)


def test_every_option_has_its_art():
    for C in X.TREE_COLORS:
        XP.Kit(f"tree-{C}")
    assert set(X.TOPPERS) == set(XP.STARS)
    assert set(X.BALLS) - {"mezcla", "sin"} <= set(XP.SETS)
