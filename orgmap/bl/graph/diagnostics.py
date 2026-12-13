"""Tier: BL · Graph stage · Secondary diagnostics for structure, stability and time."""

from collections import Counter, defaultdict
from heapq import nsmallest
from itertools import combinations

import networkx as nx  # type: ignore[import-untyped]
import numpy as np
from scipy import sparse  # type: ignore[import-untyped]
from scipy.optimize import linprog  # type: ignore[import-untyped]

from orgmap.bl.graph.hierarchy import spring_scores
from orgmap.bl.graph.network import Network, Output


def k_core(net: Network) -> Output:
    simple = net.graph.as_undirected(mode="collapse")
    return net.ranked(dict(zip(net.names, simple.coreness(), strict=True)))


def community_stability(net: Network) -> Output:
    """Keep integer counts only, after the pair-space preflight."""
    counts: Counter[tuple[str, str]] = Counter()
    for resolution in net.query.resolutions:
        for trial in range(net.query.runs):
            labels = net.partition(resolution, (net.config.random_seed + trial) % (2**31))
            groups: dict[int, list[str]] = defaultdict(list)
            for account, group in zip(net.names, labels, strict=True):
                groups[group].append(account)
            for names in groups.values():
                counts.update(combinations(names, 2))
    total = net.query.runs * len(net.query.resolutions)
    pairs = combinations(net.names, 2)
    top = nsmallest(net.query.top_n, pairs, key=lambda p: (-counts[p], p))
    return [{"account": a, "other": b, "score": counts[a, b] / total} for a, b in top], {
        "partitions": total
    }


def agony_levels(net: Network) -> Output:
    """Incidence constraints with slack are totally unimodular, so LP gives integer levels."""
    if not net.data.edges:
        return [], {"weak_structure": True}
    n, m = len(net.names), len(net.data.edges)
    sources, targets = zip(*net.graph.get_edgelist(), strict=True)
    index = np.arange(m)
    outgoing = sparse.csr_matrix((np.ones(m), (index, sources)), shape=(m, n))
    incoming = sparse.csr_matrix((np.ones(m), (index, targets)), shape=(m, n))
    # cost = sum(weight * max(level(src) - level(dst) + 1, 0))
    limits = sparse.hstack([outgoing - incoming, -sparse.eye(m)])
    solved = linprog(
        np.r_[np.zeros(n), net.graph.es["weight"]],
        A_ub=limits,
        b_ub=-np.ones(m),
        bounds=[(0, net.query.max_levels - 1)] * n + [(0, None)] * m,
        method="highs-ds",
    )
    if not solved.success:
        raise ArithmeticError("Agony optimization did not converge")
    levels = {k: int(round(solved.x[i])) for k, i in net.index.items()}
    rows, _ = net.ranked({k: -v for k, v in levels.items()}, level=levels)
    _, p = spring_scores(net, significance=True)
    return rows, {
        "agony": float(solved.fun),
        "p_value": p,
        "weak_structure": n < net.config.weak_group_size
        or p is None
        or p > net.config.significance,
    }


def hits(net: Network) -> Output:
    """Uniform initialization avoids random singular-vector choices for tied components."""
    if not net.data.edges:
        return [], {"reason": "No directed links"}
    hubs = np.ones(len(net.names))
    for _ in range(net.config.hits_iterations):
        authority = net.matrix.T @ hubs
        authority /= authority.sum()
        updated = net.matrix @ authority
        updated /= updated.sum()
        if np.linalg.norm(updated - hubs, 1) <= net.config.hits_tolerance:
            break
        hubs = updated
    else:
        raise ArithmeticError("HITS did not converge. Increase hits_iterations")
    return net.ranked(
        dict(zip(net.names, authority.tolist(), strict=True)),
        hub=dict(zip(net.names, updated.tolist(), strict=True)),
    )


def tree_checks(net: Network) -> Output:
    tree = nx.DiGraph()
    tree.add_edges_from((e.manager, e.report) for e in net.query.managers)
    if any(n > 1 for _, n in tree.in_degree()) or not nx.is_directed_acyclic_graph(tree):
        raise ValueError("Tree checks require one manager per report and no cycles")
    depths: dict[str, int] = {}
    flags = {}
    units = net.query.units
    for k in nx.topological_sort(tree):
        parent = next(tree.predecessors(k), None)
        depths[k] = depths[parent] + 1 if parent else 0
        flags[k] = {
            "wide": tree.out_degree(k) > net.config.wide_span,
            "deep": depths[k] > net.config.deep_tree,
            "different_unit": bool(
                parent and k in units and parent in units and units[k] != units[parent]
            ),
        }
    return net.ranked(dict(tree.out_degree()), depth=depths, flags=flags)


def structural_holes(net: Network) -> Output:
    """Use a sparse two-hop product per ego to avoid a dense company-wide projection."""
    sym = (net.matrix + net.matrix.T).tocsr()
    if not sym.nnz:
        return [], {"reason": "No contacts"}
    sums = sym.sum(axis=1).A1
    peaks = sym.max(axis=1).toarray().ravel()
    probabilities = sparse.diags(1 / np.where(sums, sums, 1)) @ sym
    normalized = sparse.diags(1 / np.where(peaks, peaks, 1)) @ sym
    constraints, sizes = {}, {}
    for name in net.selected():
        row = probabilities.getrow(net.index[name])
        peers = row.indices
        if len(peers):
            direct_indirect = (row + row @ probabilities)[:, peers]
            constraints[name] = float(direct_indirect.power(2).sum())
            sizes[name] = float(len(peers) - (row @ normalized[peers].T).sum())
    return net.ranked(sizes, constraint=constraints)


def cross_community_ratio(net: Network) -> Output:
    total: Counter[str] = Counter()
    external: Counter[str] = Counter()
    for e in net.data.edges:
        total[e.src] += e.n
        if net.communities[e.src] != net.communities[e.dst]:
            external[e.src] += e.n
    return net.ranked({k: external[k] / total[k] for k in net.selected() if total[k]})


def time_of_day_profile(net: Network) -> Output:
    total, working = net.data.pair_total, net.data.working_hours
    return [
        {
            "account": net.account,
            "other": net.other,
            "score": working / total if total else None,
            "working": working,
            "off_hours": total - working,
        }
    ], {"timezone": "UTC"}


def shortest_path(net: Network) -> Output:
    start, end = net.index[net.account], net.index[net.other]
    if not np.isfinite(net.graph.distances(source=start, target=end)[0][0]):
        return [], {"reachable": False}
    path = net.graph.get_shortest_paths(start, to=end)[0]
    return [
        {"account": net.names[i], "score": step} for step, i in enumerate(path[: net.query.top_n])
    ], {
        "reachable": True,
        "distance": len(path) - 1,
        "truncated": len(path) > net.query.top_n,
    }
