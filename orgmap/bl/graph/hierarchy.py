"""Tier: BL · Graph stage · Treat directional evidence as fallible ranking signals."""

from collections import Counter, defaultdict
from math import ceil

import networkx as nx  # type: ignore[import-untyped]
import numpy as np
from scipy import sparse  # type: ignore[import-untyped]
from scipy.sparse.linalg import cg  # type: ignore[import-untyped]

from orgmap.bl.graph.membership import pagerank
from orgmap.bl.graph.network import Network, Output
from orgmap.shared.models.edge import Edge
from orgmap.shared.models.graph import ManagerEdge


def _solve(matrix: sparse.csr_matrix, rhs: np.ndarray) -> np.ndarray:
    # Conjugate gradients avoid sparse-factorization fill-in on high-degree hubs.
    solution, status = cg(matrix, rhs)
    if status != 0:
        raise ArithmeticError("SpringRank did not converge. Increase graph regularization")
    return solution


def spring_scores(net: Network, *, significance: bool) -> tuple[dict[str, float], float | None]:
    if not net.data.edges:
        return dict.fromkeys(net.names, 0.0), None
    adj = net.matrix
    symmetric = adj + adj.T
    diagonal = symmetric.sum(axis=1).A1 + net.config.regularization
    laplacian = sparse.diags(diagonal) - symmetric
    rhs = (adj - adj.T).sum(axis=1).A1
    scores = _solve(laplacian, rhs)
    values = dict(zip(net.names, scores.tolist(), strict=True))
    if not significance:
        return values, None
    # Randomize directions under the null while preserving unordered pair strength.
    rng = np.random.default_rng(net.config.random_seed)
    pairs = sparse.triu(symmetric, k=1).tocoo()
    observed = float(scores @ rhs)
    extreme = 0
    for _ in range(net.config.null_trials):
        if net.query.layer == "starter":
            counts = pairs.data.astype(np.int64)
            flows = 2 * rng.binomial(counts, 0.5) - counts
        else:
            flows = rng.choice([-1, 1], size=len(pairs.data)) * pairs.data
        null_rhs = np.zeros(len(net.names))
        np.add.at(null_rhs, pairs.row, flows)
        np.add.at(null_rhs, pairs.col, -flows)
        extreme += int(float(_solve(laplacian, null_rhs) @ null_rhs) >= observed)
    return values, (extreme + 1) / (net.config.null_trials + 1)


def springrank(net: Network) -> Output:
    scores, p = spring_scores(net, significance=True)
    rows, _ = net.ranked(scores)
    return rows, {"p_value": p, "weak_structure": p is None or p > net.config.significance}


def powerrank(net: Network) -> Output:
    if not net.data.edges:
        return [], {"reason": "No weighted dialogue acts in scope"}
    return net.ranked(pagerank(net, power=True))


def contact_profile(net: Network) -> Output:
    if net.starter is None:
        raise ValueError("Contact profiles require the corresponding starter graph")
    starter = Network(net.starter, net.query.model_copy(update={"layer": "starter"}), net.config)
    ranks, _ = spring_scores(starter, significance=False)
    ordered = sorted(ranks.values(), reverse=True)
    threshold = ordered[ceil(len(ordered) * net.config.high_rank_fraction) - 1] if ordered else 0
    contacts: dict[str, list[Edge]] = defaultdict(list)
    for e in net.data.edges:
        contacts[e.src].append(e)
    seeds = set(net.data.seeds)
    profiles = {}
    for name in net.selected():
        edges = contacts[name]
        count = max(1, len(edges))
        calls = sum(e.n for e in edges)
        profiles[name] = {
            "communities": dict(Counter(str(net.communities[e.dst]) for e in edges)),
            "seed_fraction": sum(e.dst in seeds for e in edges) / count,
            "high_rank_fraction": sum(ranks[e.dst] > 0 and ranks[e.dst] >= threshold for e in edges)
            / count,
            "mean_call_minutes": sum(e.minutes for e in edges) / calls if calls else None,
        }
    return net.ranked({k: len(contacts[k]) for k in profiles}, profile=profiles)


def edmonds_tree(
    managers: list[ManagerEdge], root_threshold: float = 0.0, accounts: list[str] | None = None
) -> dict[str, str | None]:
    """The virtual root competes with each manager, including inside a cycle."""
    names = set(accounts or [])
    for edge in managers:
        names.update((edge.report, edge.manager))
    if not names:
        return {}
    # Integer IDs cannot collide with the string labels NetworkX creates for contracted cycles.
    ordered = sorted(names)
    ids = {name: i for i, name in enumerate(ordered)}
    root = len(ordered)
    graph = nx.DiGraph()
    graph.add_weighted_edges_from((root, i, root_threshold) for i in range(root))
    for edge in sorted(managers, key=lambda e: (e.manager, e.report, e.weight)):
        if edge.manager != edge.report and edge.weight > root_threshold:
            graph.add_edge(ids[edge.manager], ids[edge.report], weight=edge.weight)
    tree = nx.maximum_spanning_arborescence(graph)
    return {ordered[b]: None if a == root else ordered[a] for a, b in tree.edges}


def manager_ranking(net: Network) -> Output:
    parents = edmonds_tree(net.query.managers, net.query.root_threshold)
    weights: dict[tuple[str, str], float] = {}
    for e in net.query.managers:
        key = e.manager, e.report
        weights[key] = max(weights.get(key, e.weight), e.weight)
    values = {
        k: weights[p, k] if p is not None else net.query.root_threshold for k, p in parents.items()
    }
    return net.ranked(values, manager=parents)


def betweenness(net: Network) -> Output:
    n = len(net.names)
    if not net.large:
        return net.ranked(nx.betweenness_centrality(net.small))
    rng = np.random.default_rng(net.config.random_seed)
    size = min(net.config.sample, n)
    sources = rng.choice(n, size=size, replace=False).tolist()
    raw = net.graph.betweenness(directed=True, sources=sources)
    scale = n / (size * max(1, (n - 1) * (n - 2)))
    rows, _ = net.ranked({k: raw[i] * scale for k, i in net.index.items()})
    return rows, {"sample_size": size}
