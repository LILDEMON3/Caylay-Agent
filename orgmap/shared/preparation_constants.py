"""Tier: Cross-cutting · Keep the preparation and preview budgets together."""

from typing import Final

RENDER_BATCH: Final = 250
PAIR_BUDGET: Final = 8192
MAX_PAIR_BUDGET: Final = 262144
MAX_PREVIEW: Final = 500
PREVIEW: Final = 50
EXPANSION_WEIGHT: Final = 0.5
NOISE: Final = ("[noise]", "[silence]", "[inaudible]")
