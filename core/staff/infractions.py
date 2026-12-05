"""
Issuing infractions: the rules shared by /infraction issue and the website, so both escalate, record and
announce an infraction exactly the same way. What happens after (logs, DMs, role changes, approvals) stays in
the event listeners: "infraction", "infraction_approval", "infraction_void", "infraction_log".
"""

import random
import re
import string
from datetime import datetime

EXPIRATION = re.compile(r"^\d+[mhdws]$")
MAX_STEPS = 30


def TypeAllowed(author, type_doc: dict | None) -> bool:
    """An infraction type can be limited to some roles (RequiredRoles)."""
    if not type_doc or not type_doc.get("RequiredRoles"):
        return True
    return any(R.id in type_doc.get("RequiredRoles", []) for R in getattr(author, "roles", []))


async def Escalate(db, guild_id: int, staff_id: int, action: str) -> dict:
    """
    Follows the types' escalation rules (Threshold -> Next Type) from `action`.
    Returns {"action": final type, "original": the one asked for last, "chain": steps, "escalated",
    "next_type", "type_doc": the final type's settings (what the "infraction" listener receives)}.
    """
    Org, Chain, Escalated, NextType, TypeDoc = action, [], False, None, None
    for _ in range(MAX_STEPS):
        TypeDoc = await db["infractiontypeactions"].find_one({"guild_id": guild_id, "name": action})
        if not TypeDoc:
            break
        Rule = TypeDoc.get("Escalation")
        if not Rule:
            break
        NextType = Rule.get("Next Type")
        try:
            Threshold = int(Rule.get("Threshold"))
        except (ValueError, TypeError):
            break
        if not NextType:
            break
        Count = await db["infractions"].count_documents(
            {"guild_id": guild_id, "staff": staff_id, "action": action, "Upscaled": {"$exists": False}}
        )
        if Count + 1 < Threshold:
            break
        Chain.append({"action": action, "count": Count + 1, "threshold": Threshold})
        Org, action, Escalated = action, NextType, True
    return {"action": action, "original": Org, "chain": Chain, "escalated": Escalated, "next_type": NextType, "type_doc": TypeDoc}


def Document(guild_id: int, staff_id: int, manager_id: int, plan: dict, reason: str, notes: str,
             expiration: datetime | None, anonymous, approval: bool, source: str | None = None) -> dict:
    Doc = {
        "guild_id": guild_id,
        "staff": staff_id,
        "management": manager_id,
        "action": plan["action"],
        "reason": reason,
        "notes": notes if notes else "`N/A`",
        "expiration": expiration,
        "random_string": "".join(random.choices(string.ascii_uppercase + string.digits, k=10)),
        "annonymous": anonymous,
        "timestamp": datetime.now(),
    }
    if approval:
        Doc["ApprovalStatus"] = True
    if plan["next_type"] and plan["escalated"]:
        Doc["EscalatedFrom"] = plan["original"]
        Doc["EscalationChain"] = list(plan["chain"])
    if source:
        Doc["Source"] = source  # "web": issued from the website
    return Doc


def SkipEscalation(doc: dict, plan: dict):
    """The "Yes + Ignore Escalation" answer: record the type that was asked for, without running the escalated one."""
    doc["action"] = plan["original"]
    doc["skipExec"] = True


def NeedsApproval(config: dict) -> bool:
    Approval = (config.get("Infraction") or {}).get("Approval")
    return bool(Approval and Approval.get("channel") is not None)


async def Commit(db, dispatch, config: dict, doc: dict, plan: dict):
    """Marks the infractions that escalated, saves the new one and tells the listeners. Returns its _id."""
    if plan["next_type"] and plan["escalated"]:
        await db["infractions"].update_many(
            {"guild_id": doc["guild_id"], "staff": doc["staff"], "action": plan["original"], "Upscaled": {"$exists": False}},
            {"$set": {"Upscaled": True}},
        )
    Result = await db["infractions"].insert_one(doc)
    if doc.get("ApprovalStatus"):
        dispatch("infraction_approval", Result.inserted_id, config)
    else:
        dispatch("infraction", Result.inserted_id, config, plan["type_doc"])
    return Result.inserted_id
