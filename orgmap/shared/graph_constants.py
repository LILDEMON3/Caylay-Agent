"""Tier: Cross-cutting · Defaults for reproducible, bounded graph requests."""

GRAPH_TOOLS = {
    "personalised_pagerank": "Proximity along contact paths to the original seeds.",
    "seed_expansion_sweep": "Prefix of the proximity ranking with least boundary conductance.",
    "seed_share": "Fraction of observed conversations with seeds and distinct seed count.",
    "endpoint_overlap": "Discounted endpoint co-use with seeds, excluding shared lines.",
    "structural_similarity": "Contact and community overlap relative to account.",
    "contact_profile": "Contact communities, starter ranks, seed fraction and call lengths.",
    "observation_status": "Query batch, coverage and lower-bound flags.",
    "leiden": "Memberships in densely connected groups.",
    "springrank": "Direction-based scores with a random orientation null test.",
    "powerrank": "PageRank credit flowing back to speakers of weighted acts.",
    "session_starter_balance": "Initiations in either direction for account and other.",
    "edmonds_tree": "Maximum-weight branching of supplied manager candidates.",
    "betweenness": "Frequency on shortest paths, sampled for large graphs.",
    "neighbors": "Strongest outgoing contacts of account.",
    "k_core": "Deepest mutually connected core containing each account.",
    "community_stability": "Co-assignment frequency over repeated partitions.",
    "agony_levels": "Levels minimizing weighted upward-edge penalties.",
    "hits": "Incoming authority versus outgoing hub scores.",
    "tree_checks": "Span, depth and cross-unit reporting checks for supplied managers.",
    "structural_holes": "Constraint and effective size of a contact network.",
    "cross_community_ratio": "Fraction of conversations across community boundaries.",
    "rank_over_time": "Repeat metric for the requested UTC months.",
    "time_of_day_profile": "Weekday working-hours and off-hours counts for a pair.",
    "shortest_path": "Shortest directed contact path from account to other.",
}
DEFAULT_LAYERS = {
    "springrank": "starter",
    "agony_levels": "starter",
    "powerrank": "acts",
    "session_starter_balance": "starter",
    "endpoint_overlap": "endpoints",
}
FIXED_LAYERS = {
    "seed_share": "comms",
    "contact_profile": "comms",
    "time_of_day_profile": "comms",
    "cross_community_ratio": "comms",
    "endpoint_overlap": "endpoints",
    "session_starter_balance": "starter",
    "powerrank": "acts",
}
PAIR_TOOLS = frozenset({"session_starter_balance", "shortest_path", "time_of_day_profile"})
ACCOUNT_TOOLS = PAIR_TOOLS | {"neighbors", "structural_similarity"}
LAYERS = ("comms", "starter", "endpoints", "acts")
DEFAULT_COMBINATION = dict.fromkeys(LAYERS, 1.0)
DEFAULT_GRAPH_SEED = 42
DEFAULT_MEMORY_MIB = 256
DEFAULT_SMALL_GRAPH = 500
DEFAULT_MIN_CONVERSATIONS = 1
DEFAULT_TOP_N = 10
MAX_TOP_N = 100
DEFAULT_RADIUS = 1
MAX_RADIUS = 5
DEFAULT_ACCEPTED_WEIGHT = 0.5
DEFAULT_DAMPING = 0.85
DEFAULT_RESOLUTION = 1.0
DEFAULT_RESOLUTIONS = (0.5, 1.0, 1.5)
DEFAULT_REPETITIONS = 5
DEFAULT_NULL_TRIALS = 99
DEFAULT_LEVELS = 6
DEFAULT_SAMPLE = 64
DEFAULT_REGULARIZATION = 1e-6
DEFAULT_WORK_START = 9
DEFAULT_WORK_END = 17
DEFAULT_WIDE_SPAN = 12
DEFAULT_DEEP_TREE = 7
DEFAULT_HIGH_RANK_FRACTION = 0.25
DEFAULT_WEAK_GROUP_SIZE = 10
DEFAULT_SIGNIFICANCE = 0.05
MAX_MONTHS = 36
MAX_REQUESTS = 64
DEFAULT_ROOT_WEIGHT = 0.0
BATCH_SIZE = 2048
NODE_BYTES = 4096
EDGE_BYTES = 2048
PAIR_BYTES = 256
MIB = 1024 * 1024
GRAPH_VERSION = "graph-v1"
MONTH_PATTERN = r"^[0-9]{4}-(0[1-9]|1[0-2])$"
DEFAULT_HITS_ITERATIONS = 1000
DEFAULT_HITS_TOLERANCE = 1e-8
DOSSIER_RANKS = frozenset({"springrank", "agony_levels", "powerrank"})
MAX_REPETITIONS = 100
MAX_RESOLUTIONS = 20
