from types import SimpleNamespace as N

from core.staff.hierarchy import CanActOn


class Role:
    def __init__(self, position):
        self.position = position

    def __le__(self, other):
        return self.position <= other.position


def M(uid, pos, owner=1):
    return N(id=uid, top_role=Role(pos), display_name=f"m{uid}", guild=N(owner_id=owner))


def test_rules():
    assert CanActOn(M(2, 10), M(3, 5)) is None
    assert "igual o superior" in CanActOn(M(2, 5), M(3, 5))
    assert "igual o superior" in CanActOn(M(2, 5), M(3, 9))
    assert "ti mismo" in CanActOn(M(2, 10), M(2, 10))
    assert CanActOn(M(1, 1), M(3, 99)) is None  # the owner
    assert "ti mismo" in CanActOn(M(1, 1), M(1, 1))
    assert CanActOn(M(2, 10), N(id=9, display_name="gone")) is None  # left the server
