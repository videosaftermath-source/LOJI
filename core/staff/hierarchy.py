"""
Who can act on whom: nobody can sanction, suspend or demote themselves, or someone whose highest role
is the same as or above their own. The server owner can act on anyone but themselves.
Used by /infraction (one or several), /suspend and the website's staff panel.
"""


def CanActOn(actor, target) -> str | None:
    """None if `actor` may act on `target`; otherwise the reason (in Spanish, safe to show)."""
    if getattr(target, "id", None) == getattr(actor, "id", None):
        return "No puedes hacerte esto a ti mismo."
    Guild = getattr(actor, "guild", None)
    if Guild is not None and getattr(Guild, "owner_id", None) == actor.id:
        return None
    TargetTop = getattr(target, "top_role", None)
    ActorTop = getattr(actor, "top_role", None)
    if TargetTop is None or ActorTop is None:
        return None  # not in the server any more: there's no rank to compare
    if ActorTop <= TargetTop:
        return f"**{getattr(target, 'display_name', 'Esa persona')}** tiene un rango igual o superior al tuyo."
    return None
