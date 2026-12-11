"""La Casa de té: Xiao Yue's teas cost 60 and you hold the cup for an hour."""

import pytest

from core.city import tea as TE
from core.city.rules import CityError
from core.economy.service import EconomyService
from tests.city.test_city import G, Balance, Rich, Run, Web


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def Setup():
    _, db = Web()
    clock = Clock()
    return TE.TeaHouse(db, EconomyService(db), clock=clock), db, clock


def test_buying_a_tea_charges_and_puts_it_in_your_hand_for_an_hour():
    tea, db, clock = Setup()
    Rich(db, 1, 1000)
    Out = Run(tea.Buy(G, 1, "matcha"))
    assert Out["tea"] == {"id": "matcha", "until": 1000_000 + 60 * 60_000} and Out["id"] == "1"
    assert Balance(db, 1) == 1000 - TE.PRICE
    assert Run(tea.Current(G, 1))["id"] == "matcha"
    S = Run(tea.State(G, 1))
    assert S["drunk"] == 1 and len(S["teas"]) == len(TE.TEAS)
    clock.t += 3601
    assert Run(tea.Current(G, 1)) is None


def test_no_money_or_a_tea_not_on_the_menu():
    tea, db, _ = Setup()
    Rich(db, 1, 10)
    with pytest.raises(CityError) as e:
        Run(tea.Buy(G, 1, "jazmin"))
    assert e.value.status == 402 and Balance(db, 1) == 10
    with pytest.raises(CityError):
        Run(tea.Buy(G, 1, "cafe"))
    assert Run(tea.Current(G, 1)) is None
