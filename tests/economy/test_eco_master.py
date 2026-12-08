"""The economy game master role: runs /eco-gm (gacha and pets) without being an admin."""

import os

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")

from types import SimpleNamespace as N  # noqa: E402

from core.bot.permissions import RequireAdmin, RequireEcoMaster  # noqa: E402

GM, ADMIN, OTHER = 10, 20, 30


def member(*role_ids, administrator=False):
    return N(roles=[N(id=R) for R in role_ids], guild_permissions=N(administrator=administrator))


CONFIG = {"Permissions": {"adminrole": [ADMIN], "ecomaster": [GM]}}


def test_game_master_role_passes():
    assert RequireEcoMaster(CONFIG, member(GM))


def test_game_master_is_not_an_admin():
    assert not RequireAdmin(CONFIG, member(GM))


def test_admins_still_manage_the_gacha():
    assert RequireEcoMaster(CONFIG, member(ADMIN))
    assert RequireEcoMaster(CONFIG, member(OTHER, administrator=True))


def test_anyone_else_is_refused():
    assert not RequireEcoMaster(CONFIG, member(OTHER))


def test_works_before_the_role_is_set():
    assert not RequireEcoMaster({"Permissions": {"adminrole": [ADMIN]}}, member(OTHER))
    assert RequireEcoMaster({}, member(OTHER, administrator=True))


def test_gacha_and_pets_moved_to_eco_gm():
    from discord.ext import commands

    from cogs.Modules.Economy.admin import EconomyAdmin

    Groups = {C.name: C.app_command for C in EconomyAdmin.__cog_commands__ if isinstance(C, commands.HybridGroup)}
    Gm = {C.name for C in Groups["eco-gm"].commands}
    Admin = {C.name for C in Groups["eco-admin"].commands}
    assert Gm == {"gacha", "mascotas", "regalar-mascota"}
    assert not Gm & Admin
    # No default_permissions: the game master needs to see the command in Discord.
    assert Groups["eco-gm"].default_permissions is None
