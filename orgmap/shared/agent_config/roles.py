"""Tier: Shared · roles."""

ORCHESTRATOR = "orchestrator"
IDENTITY = "identity-researcher"
MEMBERSHIP = "membership-researcher"
STRUCTURE = "structure-researcher"
ROLES = {
    "mention": IDENTITY,
    "identity": IDENTITY,
    "relation_to_unit": MEMBERSHIP,
    "unit": STRUCTURE,
    "function": STRUCTURE,
    "level": STRUCTURE,
    "manager": STRUCTURE,
    "works_on": STRUCTURE,
    "reports": STRUCTURE,
}
