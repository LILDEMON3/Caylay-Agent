"""Tier: BL · Phase 5 · Keep comparison rules and the independent checker's remit explicit."""

PUNCTUATION = str.maketrans(
    {
        **dict.fromkeys("‘’‛‚′", "'"),
        **dict.fromkeys("“”„‟«»″", '"'),
        **dict.fromkeys("‐‑‒–—―−", "-"),
    }
)
DEFAULT_THRESHOLD = 90.0
RANK = {"not_supported": 0, "weak": 1, "behavioural": 2, "explicit": 3}
