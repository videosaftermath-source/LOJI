"""
Termination: the sanction takes away every staff role the person has, except the medals (those are earned
for good and stay). Staff roles are everything the bot knows as staff:

- /config → Permisos: staff, administración and Game Master de economía;
- the promotion hierarchy (single or every department of the multi system);
- Mando Central: staff role, profile ranks, high offices and departments;
- the ticket panels' staff roles.

The removed roles are saved on the infraction ("RemovedRoles"), so voiding it gives them back.
"""

TERMINATION = {"termination", "terminación", "terminacion", "despido"}


def IsTermination(action: str | None) -> bool:
    return (action or "").strip().lower() in TERMINATION


def Ids(value) -> set[int]:
    if value is None:
        return set()
    if not isinstance(value, (list, tuple, set)):
        value = [value]
    Out = set()
    for V in value:
        try:
            Out.add(int(V))
        except (TypeError, ValueError):
            pass
    return Out


def StaffRoleIds(config: dict, mail: dict | None, panels: list[dict]) -> set[int]:
    """Every role id the bot treats as staff."""
    Found = set()
    Perms = (config or {}).get("Permissions") or {}
    for Key in ("staffrole", "adminrole", "ecomaster"):
        Found |= Ids(Perms.get(Key))
    System = ((config or {}).get("Promo") or {}).get("System") or {}
    Found |= Ids((System.get("single") or {}).get("Hierarchy"))
    for Group in (System.get("multi") or {}).get("Departments") or []:
        for Dept in Group if isinstance(Group, list) else [Group]:
            Found |= Ids((Dept or {}).get("ranks"))
    if mail:
        Found |= Ids(mail.get("staff_role")) | Ids(mail.get("profile_roles"))
        for Office in (mail.get("offices") or {}).values():
            Found |= Ids((Office or {}).get("role"))
        for Dept in mail.get("departments") or []:
            Found |= Ids(Dept.get("role"))
    for Panel in panels or []:
        Found |= Ids(Panel.get("permissions"))
    return Found


def ToRemove(member_roles, staff_ids: set[int], medal_ids: set[int]) -> list:
    """The member's staff roles minus the medals."""
    return [R for R in member_roles if R.id in staff_ids and R.id not in medal_ids]
