"""Tier: Shared · tools · permissions."""

from ..roles import IDENTITY, MEMBERSHIP, ORCHESTRATOR, STRUCTURE
from .graph import GRAPH_TOOLS
from .helpers import INVESTIGATE

COMMON = {
    INVESTIGATE,
    "get_dossier",
    "get_sources",
    "get_transcript",
    "search_mentions",
    "sql_query",
    "get_mentions",
    "post_finding",
    "read_findings",
    "mention_candidates",
    "splink_candidates",
    "preview_tree",
    *GRAPH_TOOLS,
}
DECIDE = {"mark_unresolved", "submit_verdict"}
GRANTS = {
    ORCHESTRATOR: COMMON | {"claim_items", "release_item", "propose_expansion"},
    IDENTITY: COMMON | DECIDE | {"resolve_entity", "merge_persons", "split_person"},
    MEMBERSHIP: COMMON | DECIDE | {"propose_expansion"},
    STRUCTURE: COMMON | DECIDE,
}
BUILTINS = {"ls", "read_file", "write_file", "edit_file", "write_todos"}
READ = {"get_sources", "get_dossier", "get_mentions"}
SEARCH = READ | {"get_transcript", "search_mentions"}
READ_TOOLS = {
    "custom": SEARCH,
    "summary": {"get_transcript"},
    "name": SEARCH,
    "account": READ | {"splink_candidates", "mention_candidates", "endpoint_overlap"},
    "mention": SEARCH | {"mention_candidates"},
    "community": READ
    | {"leiden", "seed_share", "personalised_pagerank", "contact_profile", "community_stability"},
    "transcript": SEARCH,
    "counterevidence": SEARCH | {"read_findings", "observation_status"},
    "graph": READ | set(GRAPH_TOOLS),
    "manager": SEARCH | {"powerrank", "springrank", "session_starter_balance"},
}
CUSTOM_TOOLS = set.union(*READ_TOOLS.values()) | {"sql_query", "preview_tree"}

CHART_READS = {"get_sources", "get_dossier", "get_transcript", "read_findings"}
