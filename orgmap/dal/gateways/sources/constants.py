"""Tier: DAL · Isolate source transport and text format policies."""

import re
from typing import Final

RETRY_STATUSES: Final = frozenset({408, 429, 500, 502, 503, 504})
LABEL: Final = re.compile(r"^(?:speaker\s+|side\s+)?([ab12])\s*:\s*(.*)$", re.IGNORECASE)
SENTENCES: Final = re.compile(r"(?<=[.!?。！？])\s+|\n+")
SIDES: Final = {"a": "a", "b": "b", "1": "a", "2": "b"}
