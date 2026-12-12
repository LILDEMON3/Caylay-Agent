"""Tier: BL · Graph stage · Measure contact proximity without assigning membership."""

from collections import Counter, defaultdict

import networkx as nx  # type: ignore[import-untyped]

from orgmap.bl.graph.network import Network, Output


def pagerank(net: Network, *, power: bool = False) -> dict[str, float]:
    if not net.names:
        return {}
    seeds = set(net.data.seeds)
    accepted = set(net.query.accepted)
    weights = {
        k: 1.0 if power or k in seeds else net.config.accepted_weight if k in accepted else 0.0
        for k in net.names
    }
    if not any(weights.values()):
        raise ValueError("Choose a scope containing at least one personalization account")
    if net.large:
        graph = net.graph.copy() if power else net.graph
        if power:
            graph.reverse_edges()
        values = graph.personalized_pagerank(
            weights="weight", damping=net.config.damping, reset=list(weights.values())
        )
        return dict(zip(net.names, values, strict=True))
    graph = net.small.reverse(copy=False) if power else net.small
    return nx.pagerank(graph, alpha=net.config.damping, personalization=weights)


def personalised_pagerank(net: Network) -> Output:
    return net.ranked(pagerank(net))


def seed_expansion_sweep(net: Network) -> Output:
    """Update the undirected cut incrementally, counting each directed arc once."""
    scores = pagerank(net)
    order = sorted(scores, key=lambda k: (-scores[k], k))
    matrix = (net.matrix + net.matrix.T).tocsr()
    total = float(matrix.sum())
    volume = cut = 0.0
    seen: set[int] = set()
    best, size = float("inf"), 0
    for i, name in enumerate(order[:-1], 1):
        index = net.index[name]
        seen.add(index)
        row = matrix.getrow(index)
        volume += float(row.sum())
        cut += sum(-w if j in seen else w for j, w in zip(row.indices, row.data, strict=True))
        side = min(volume, total - volume)
        if side > 0 and cut / side < best:
            best, size = max(0.0, float(cut / side)), i
    inside = set(order[:size])
    rows, _ = net.ranked(scores, inside={name: name in inside for name in order})
    return rows, {"conductance": best if size else None, "prefix_size": size}


def seed_share(net: Network) -> Output:
    obs = net.data.observations
    counts = {k: obs[k].distinct_seeds for k in net.selected()}
    values = {k: obs[k].seed_conversations / max(1, obs[k].observed_conversations) for k in counts}
    return net.ranked(values, distinct_seeds=counts)


def endpoint_overlap(net: Network) -> Output:
    seeds = set(net.data.seeds)
    scores: dict[str, float] = dict.fromkeys(net.selected(), 0.0)
    counts: Counter[str] = Counter()
    for edge in net.data.edges:
        if edge.src in scores and edge.dst in seeds:
            scores[edge.src] += edge.weight
            counts[edge.src] += edge.n
    return net.ranked(scores, shared_seed_endpoint_pairs=counts)


def neighbors(net: Network) -> Output:
    edges = {e.dst: e for e in net.data.edges if e.src == net.account}
    return net.ranked(
        {k: e.weight for k, e in edges.items()},
        n={k: e.n for k, e in edges.items()},
        minutes={k: e.minutes for k, e in edges.items()},
    )


def observation_status(net: Network) -> Output:
    return net.ranked({k: net.data.observations[k].observed_conversations for k in net.selected()})


def leiden(net: Network) -> Output:
    counts = Counter(net.communities.values())
    return net.ranked({k: counts[c] for k, c in net.communities.items()}, community=net.communities)


def session_starter_balance(net: Network) -> Output:
    a, b = net.account, net.other
    counts = {(e.src, e.dst): e.n for e in net.data.edges if {e.src, e.dst} == {a, b}}
    forward, reverse = counts.get((a, b), 0), counts.get((b, a), 0)
    rows, _ = net.ranked({a: forward, b: reverse})
    return rows, {
        "reciprocity": 2 * min(forward, reverse) / (forward + reverse)
        if forward + reverse
        else None
    }


def structural_similarity(net: Network) -> Output:
    """Compare sparse profiles without constructing a quadratic similarity matrix."""
    source = net.index[net.account]
    contacts = net.matrix
    profile: dict[int, set[int]] = defaultdict(set)
    for i, j in net.graph.get_edgelist():
        profile[i].add(net.communities[net.names[j]])
    dot = (contacts @ contacts.getrow(source).T).toarray().ravel()
    norms = contacts.multiply(contacts).sum(axis=1).A1 ** 0.5
    overlap, community, cosine = {}, {}, {}
    ref = set(contacts.getrow(source).indices)
    for name, i in net.index.items():
        if i == source:
            continue
        actual = set(contacts.getrow(i).indices)
        overlap[name] = len(actual & ref) / max(1, len(actual | ref))
        groups, target = profile[i], profile[source]
        community[name] = len(groups & target) / max(1, len(groups | target))
        denominator = norms[i] * norms[source]
        cosine[name] = float(dot[i] / denominator) if denominator else 0.0
    return net.ranked(cosine, contact_jaccard=overlap, community_jaccard=community)
