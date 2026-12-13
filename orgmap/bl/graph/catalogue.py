"""Tier: BL · Graph stage · Register pure tools and validate their data requirements."""

from collections.abc import Callable

from orgmap.bl.graph import diagnostics as d
from orgmap.bl.graph import hierarchy as h
from orgmap.bl.graph import membership as m
from orgmap.bl.graph.network import Network, Output
from orgmap.shared import graph_constants as c
from orgmap.shared.models.graph import GraphQuery

TOOLS: dict[str, Callable[[Network], Output]] = {
    f.__name__: f
    for f in (
        m.personalised_pagerank,
        m.seed_expansion_sweep,
        m.seed_share,
        m.endpoint_overlap,
        m.structural_similarity,
        h.contact_profile,
        m.observation_status,
        m.leiden,
        h.springrank,
        h.powerrank,
        m.session_starter_balance,
        h.betweenness,
        m.neighbors,
        d.k_core,
        d.community_stability,
        d.agony_levels,
        d.hits,
        d.tree_checks,
        d.structural_holes,
        d.cross_community_ratio,
        d.time_of_day_profile,
        d.shortest_path,
    )
}
TOOLS["edmonds_tree"] = h.manager_ranking


def resolve(query: GraphQuery) -> GraphQuery:
    name = query.tool
    if name == "rank_over_time":
        if not query.months or not query.metric:
            raise ValueError("Supply months and a metric to rank_over_time")
        name = query.metric
    if name not in TOOLS:
        raise ValueError("Unknown graph tool")
    if (name in c.ACCOUNT_TOOLS or query.radius) and not query.account:
        raise ValueError("Supply an account for this tool or ego scope")
    if name in c.PAIR_TOOLS and (not query.other or query.other == query.account):
        raise ValueError("Supply two distinct accounts for a pair tool")
    layer = query.layer or c.DEFAULT_LAYERS.get(name, "comms")
    if layer == "computers":
        layer = "endpoints"
    if name in c.FIXED_LAYERS and layer != c.FIXED_LAYERS[name]:
        raise ValueError(f"{name} requires layer {c.FIXED_LAYERS[name]}")
    if layer == "combined" and (
        set(query.combination).difference(c.LAYERS) or not any(query.combination.values())
    ):
        raise ValueError("Use recognized graph layers with at least one positive weight")
    return query.model_copy(update={"layer": layer})
