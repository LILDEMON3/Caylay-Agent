"""Tier: BL · Stage 7 descriptions visible to humans and research agents."""

VIEWS = {
    "v_person_contacts": "person_id, contact, n distinct conversations, minutes, outgoing and incoming starts",
    "v_pair_stats": "a, b canonical account pair, n conversations, minutes, a_started and b_started counts",
    "v_person_claims": "person_id subject, object, type, value, grade, msg_id and verified source quote",
    "v_mentions_of": "mention_id, cluster_id, resolved person_id, msg_id, surface_text, mentioner, addressee, started_at, quote",
    "v_mention_candidates": "cluster_id, original_cluster_id, surface_text, signals JSON for identity comparison",
    "v_shared_endpoints": "person_id, contact, endpoint_id, n_accounts using endpoint and is_shared flag",
    "v_observation": "person_id, observation coverage, first_queried_batch ID, seed origin",
}
SQL_READS = {f"select * from {view}": view for view in VIEWS}
SQL_CAP = 500
GRAPH_RANKS = ("springrank", "powerrank", "agony_levels")
ENTITY_QUESTIONS = {"manager", "reports"}
CONTEST_SIGNALS = {"explicit", "approval", "assignment"}
QUALITY = ("low", "medium", "high")
