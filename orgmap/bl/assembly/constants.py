"""Tier: BL · Separate placement policy from confidence and review thresholds."""

MEMBERS = frozenset({"core_member", "member"})
ABOVE = "higher_echelon"
OTHER = "same_function_other_unit"
SERVICE = "service_or_liaison"
UNKNOWN = "unknown"
ROOT_WEIGHT = 0.0
LOW = 1.0
MEDIUM = 2.0
HIGH = 3.0
MAX_DEPTH = 10
MAX_REPORTS = 30
DOWNGRADE = {"high": "medium", "medium": "low", "low": "low"}

CHART_BATCH = 8
CHART_PREVIEW = 450
