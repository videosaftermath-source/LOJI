import io
from types import SimpleNamespace as N

from PIL import Image

from core import credential_card as CC
from core import credentials as CR


def test_levels_titles_and_seeds():
    S = CR.Effective(1277841018825478164, {**CR.SETTINGS})
    assert S["levels"]["1"] == [1457218842383351920] and S["omni"] == [916770626356781087]
    assert CR.Level({1457218842383351920, 1397259440352395345}, 5, S) == 3  # the highest level counts
    assert CR.Level({1}, 5, S) is None and CR.Level(set(), 916770626356781087, S) == "omni"
    Mine = [N(id=1457218842383351920, position=195), N(id=1397259440352395345, position=200), N(id=7, position=300)]
    assert CR.TitleRole(Mine, S).id == 1397259440352395345  # highest card role, not any role
    Own = CR.Effective(1277841018825478164, {**CR.SETTINGS, "levels": {"1": [9]}, "omni": [3]})
    assert Own["levels"]["1"] == [9] and Own["levels"]["2"] == [1397259386992197844] and Own["omni"] == [3]
    assert "Helper" in CR.Rubric(S, 1) and CR.Rubric({"rubric": {"2": "propio"}}, 2) == "propio"
    assert CC.CleanTitle("ᗢ﹒🐲﹕Kanbu-Bugyō﹐⺌") == "KANBU-BUGYŌ" and CC.CleanTitle("l┃⛩﹒Real Cuerpo de Moderación") == "REAL CUERPO DE MODERACIÓN"
    assert CC.CardId(213062091228053505) == "SOT-2805-3505"


def test_cards_are_drawn():
    for Level in (1, 5, "omni"):
        Im = Image.open(io.BytesIO(CC.Draw(Level, "MODERADOR SENIOR DE UN NOMBRE MUY LARGO", "Alguien", 123456789012345678)))
        assert Im.size == (CC.W + 2 * CC.PAD, CC.H + 2 * CC.PAD)
