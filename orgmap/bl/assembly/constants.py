"""Tier: BL · Review thresholds and chart input bounds."""

MEMBERS = frozenset({"core_member", "member"})
ABOVE = "higher_echelon"
OTHER = "same_function_other_unit"
SERVICE = "service_or_liaison"
UNKNOWN = "unknown"
MAX_DEPTH = 10
MAX_REPORTS = 30
DOWNGRADE = {"high": "medium", "medium": "low", "low": "low"}

CHART_BATCH = 8
CHART_PREVIEW = 450
