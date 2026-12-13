"""Tier: BL · Shared thresholds and per-target examples for consistent review."""

MIN_AGREEMENT = 0.75
MIN_PAIRED_NODES = 1
CALIBRATION_TARGET = 0.95
SKILL_BYTES = 15 * 1024
RUBRIC = {
    "node": {
        "correct": "The cited role, placement and manager match the organization.",
        "wrong_department": "A finance analyst was placed in engineering.",
        "wrong_manager": "An approver is a peer from another team.",
        "wrong_role": "The engineer was labelled as a recruiter.",
        "not_a_member": "An outside supplier appears among members.",
        "duplicate_person": "Two accounts on the chart belong to one person.",
    },
    "missing_person": {"missing": "A known team member has no place on this chart."},
    "edge": {
        "correct": "The cited supervisor directly manages this report.",
        "wrong": "Only a temporary project lead approved the work.",
    },
    "quote": {
        "supports": "The speaker explicitly names their supervisor.",
        "does_not_support": "The excerpt mentions a colleague without identifying their role.",
        "misleading_out_of_context": "The next line retracts this statement.",
    },
    "verdict": {
        "agree": "The conclusion follows from all the evidence.",
        "disagree": "The speaker was referring to another team.",
    },
}
ABSTAIN = "cant_tell"
ABSTAIN_EXAMPLE = "There is too little evidence to judge."
