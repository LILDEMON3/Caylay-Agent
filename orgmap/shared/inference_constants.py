"""Tier: Shared · Initial operating limits for a single model deployment."""

TARGET_TOKENS = 32768
WINDOW_TOKENS = 65536
OUTPUT_TOKENS = 8192
REPORT_TOKENS = 2048
DELEGATE_AT = 0.60
COMPACT_AT = 0.75
TEMPLATE_MARGIN = 256
GLOBAL_SLOTS = 4
SLOT_NAMESPACE = 0x434F524E
POLL_SECONDS = 0.25
MAX_COOLDOWN = 30
OVERLOAD = {429, 503}
INVESTIGATE = "investigate"
DELEGATE_HINT = (
    "Context pressure is high. Delegate independent evidence searches with investigate. "
    "Keep only message IDs and short conclusions. Retrieve original quotes before deciding."
)
OMITTED = "[Earlier tool output removed for space. Fetch specific evidence again.]"
SHORTENED = "[Output shortened. Request a smaller page or delegate a narrower search.]"

MAX_DEPTH = 2
MAX_INVESTIGATORS = 12
PARALLEL_INVESTIGATORS = 4
MAX_REFERENCES = 8

DEPTH_CEILING = 6
SUMMARIZE = "summarize_conversation"
MAX_JOB_TOOLS = 12
SUMMARY_ROWS = 32
SUMMARY_CHARS = 4096
DEFAULT_SUMMARY = "Summarize organizational facts, decisions and conflicting evidence."
