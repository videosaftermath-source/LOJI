import asyncio
from types import SimpleNamespace as N

from core.staff.termination import IsTermination, StaffRoleIds, ToRemove


class Role:
    def __init__(self, id, managed=False):
        self.id, self.managed = id, managed

    def __lt__(self, other):
        return self.id < other.id


CONFIG = {"Permissions": {"staffrole": [10], "adminrole": [11], "ecomaster": [12]},
          "Promo": {"System": {"single": {"Hierarchy": [20, 21]}, "multi": {"Departments": [[{"name": "Mod", "ranks": [30, 31]}]]}}}}
MAIL = {"staff_role": 40, "profile_roles": [41], "medal_roles": [50, 51],
        "offices": {"tenno": {"role": 42}}, "departments": [{"role": 43}, {"role": None}]}


def test_termination_takes_every_staff_role_but_the_medals():
    assert IsTermination("Termination") and IsTermination(" despido ") and not IsTermination("Warning")
    Staff = StaffRoleIds(CONFIG, MAIL, [{"permissions": [60, "61"]}])
    assert Staff == {10, 11, 12, 20, 21, 30, 31, 40, 41, 42, 43, 60, 61}
    Roles = [Role(I) for I in (10, 21, 31, 41, 50, 51, 60, 99)]
    assert [R.id for R in ToRemove(Roles, Staff | {50}, {50, 51})] == [10, 21, 31, 41, 60]  # medals and other roles stay


def test_the_infraction_removes_them_and_saves_them_for_a_void(monkeypatch):
    import core.mail.config as C
    from cogs.Events.on_infraction import on_infractions as on_infraction
    from tests.economy.fakes import DB

    fake = DB()
    asyncio.run(fake["Panels"].insert_one({"guild": 1, "permissions": [60]}))

    class Mail:
        async def Get(self, guild_id):
            return MAIL
    monkeypatch.setattr(C, "Mail", lambda: Mail())
    Removed = []

    async def remove_roles(*roles, reason=None):
        Removed.extend(R.id for R in roles)
    Guild = N(id=1, me=N(top_role=Role(1000)))
    Staff = N(id=5, guild=Guild, roles=[Role(10), Role(21), Role(50), Role(60), Role(99), Role(2000)], remove_roles=remove_roles)
    Cog = on_infraction.__new__(on_infraction)
    Cog.client = N(db=fake)
    Done = asyncio.run(Cog.InfractionTypes({}, Staff, N(name="Jefa"), config=CONFIG, Infraction={"action": "Termination"}))
    assert sorted(Removed) == [10, 21, 60] and Done["RemovedRoles"] == [10, 21, 60]  # 50 is a medal; 2000 is above LOJI
    Removed.clear()
    asyncio.run(Cog.InfractionTypes({}, Staff, N(name="Jefa"), config=CONFIG, Infraction={"action": "Warning"}))
    assert Removed == []
