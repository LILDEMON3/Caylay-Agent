"""Tier: Shared · tools · research."""

from pydantic import BaseModel

from orgmap.shared.models import research as m

PREVIEW = {"preview_tree": "edmonds_tree"}
RESEARCH: dict[str, tuple[str, type[BaseModel]]] = {
    "get_dossier": (
        "Verified claims by type, contacts, rank signals, acts, mentions and conflicts.",
        m.Person,
    ),
    "get_sources": (
        "Retrieve verified claim quotes and original transcript segments by ID.",
        m.References,
    ),
    "get_transcript": (
        "Read an ordered pair or list of session IDs. Use next_offset to page.",
        m.Transcript,
    ),
    "sql_query": (
        "Read a fixed run view with SELECT * FROM v_name. See sql-querying for allowed views.",
        m.SQL,
    ),
    "search_mentions": ("Find segments by substring or trigram overlap.", m.Search),
    "get_mentions": ("List mention quotes by person or cluster, including witnesses.", m.Mentions),
    "mention_candidates": ("Compare account, community and co-mention signals.", m.Cluster),
    "splink_candidates": (
        "Read available identity evidence. Probabilities are absent when Splink is disabled.",
        m.Candidate,
    ),
    "resolve_entity": (
        "Resolve a claimed mention. target is account, cluster or shadow name. For split provide mention_ids.",
        m.Resolution,
    ),
    "merge_persons": ("Merge person b into a with validated evidence.", m.Merge),
    "split_person": ("Restore a secondary account as a person with evidence.", m.Split),
    "claim_items": ("Lease at most n items from the earliest unfinished round.", m.Batch),
    "release_item": ("Return one of your currently claimed items to the queue.", m.Item),
    "submit_verdict": (
        "Conclude a claimed item using a catalog ID, person ID or identity name and 1–5 source quotes.",
        m.Verdict,
    ),
    "mark_unresolved": ("Close a claimed item with the missing evidence and reason.", m.Unresolved),
    "post_finding": ("Share a question, answer, hypothesis, conflict or observation.", m.Finding),
    "read_findings": ("Read the board, newest first. Filter by person and kind.", m.Filters),
    "propose_expansion": (
        "Suggest accounts with reasons. Only the guarded pipeline may fetch data.",
        m.Proposal,
    ),
}
