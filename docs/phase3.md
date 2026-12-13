# Phase 3 · Graph evidence

## Manual review on your run

Use a prepared run whose workspace remains available. Run the graph worker job
with an empty payload after preparation. Repeat after extracting dialogue acts
and after each expansion round. Rebuilding replaces the current analytics and
invalidates cached scores. The optional job field `queries` is a list of
`GraphQuery` objects to precompute.

From the project root with the same environment and volume as the worker,
export `ORGANIZATION_ID`, `RUN_ID` and `ACCOUNT_ID` for a known input account.
This inspection uses the test environment and writes only derived results.
Run it when the run is idle.

```sh
.venv/bin/python - <<'PY'
from os import environ
from orgmap.app.container import open_runtime_databases
from orgmap.app.graph import build_service
from orgmap.app.storage import build_edges, build_workspace
from orgmap.shared.config import load_settings
from orgmap.shared.models.graph import GraphQuery
from orgmap.shared.models.scope import RunScope

settings = load_settings()
scope = RunScope(organization_id=environ["ORGANIZATION_ID"], env="test",
                 run_id=environ["RUN_ID"])
with open_runtime_databases(settings) as db:
    workspace = build_workspace(db, settings)
    graph = build_service(workspace, build_edges(workspace, db, settings))
    for tool in ("observation_status", "neighbors", "seed_share", "springrank"):
        query = GraphQuery(tool=tool, account=environ["ACCOUNT_ID"], top_n=5)
        result = graph.query(scope, query)
        print(result.model_dump_json(indent=2))
PY
```

Expect the query, resolved layer and settings, graph hash, bounded rows,
observation records and scope counts. Compare neighbors' conversation counts
against known contacts. Check the initiation direction in a familiar pair
using `session_starter_balance` with `account` and `other`. A repeated query
on unchanged inputs should keep its graph hash and answer. After extraction,
review `powerrank` as well. An empty act layer returns a reason. A missing
graph revision means that the aggregation job has not completed.

## How to read the evidence

| Tool | Reading guide |
|---|---|
| personalised_pagerank | A weighted walk repeatedly returns to seeds. Accepted additions receive less restart weight. |
| seed_expansion_sweep | Scan prefixes of that ordering. Conductance divides the crossing weight by the smaller side's total weight. A low cut suggests a boundary worth checking. |
| seed_share | Count observed conversations with seeds as a fraction of all observed conversations. The denominator includes weak ties pruned from algorithms. |
| endpoint_overlap | Sum each retained shared line's weight per seed contact. One line shared with two seeds contributes two pairs. |
| k_core | A score of three means the account survives iterative removal of nodes with fewer than three distinct neighbors. |
| structural_similarity | Compare weighted contact vectors by cosine and distinct contacts and contact communities by Jaccard. An identical nonempty set gives Jaccard one. |
| contact_profile | Review community counts, mean duration and shares of seed and highly ranked contacts. The high-rank group requires a positive starter score in the configured upper fraction. |
| observation_status | Inspect first query batch, observed contacts, conversations and scope coverage. |
| leiden | Find groups with concentrated internal ties. The score is group size. Compare labels only inside one partition. |
| community_stability | Frequent co-assignment across seeds and resolutions suggests a robust grouping. |
| springrank | Estimate scores that place senders above recipients while keeping gaps near one. The p-value measures evidence against random direction. |
| powerrank | Reverse act edges for the walk so incoming credit accrues to the speaker who directed the act. |
| session_starter_balance | Count initiations each way. Reciprocity is twice the smaller count divided by the total. Equal counts give one. |
| agony_levels | Penalize edges that go sideways or upward and solve a sparse linear program. Level zero is highest. Check the weak-structure flag. |
| hits | Authority reflects incoming links from strong hubs. A hub links to strong authorities. |
| edmonds_tree | Choose one parent per candidate while maximizing total weight without cycles. A virtual parent competes at the root threshold. If it wins, the account is unplaced. |
| tree_checks | Inspect direct reports, distance from the root and department differences for supplied manager links. Multiple parents and cycles are rejected. |
| betweenness | Measure the fraction of shortest directed paths through each account. Large scopes use sampled sources. |
| structural_holes | Large effective contact size and low Burt constraint suggest access to separate groups. |
| cross_community_ratio | Compare conversations crossing Leiden labels with all scoped conversations. |
| rank_over_time | Supply a metric and a list of UTC months in YYYY-MM form. Each month has its own observations and scores. |
| time_of_day_profile | Compare weekday working-hour starts with all other starts for the pair. |
| neighbors | Order outgoing contacts by weight and show the underlying count and minutes. |
| shortest_path | Follow the fewest directed steps. The score is the hop index. The result flags truncation. |

## Decisions and code walkthrough · 2026-12-12

1. **Aggregate before reading.** The SQL files under
   `orgmap/dal/repositories/duckdb/graph_sql` use grouping sets for each UTC
   month and the whole run. In `comms.sql`, `n / count(*) OVER (PARTITION BY
   window_id, dst)` discounts busy recipients. Doubling distinct contacts
   halves an otherwise equal tie. A partial account's contact count is a lower
   bound and its discount may be too small. In `endpoints.sql`, shared hosts
   are excluded before pairing users. The remaining weight `1 / ln(1 + users)`
   decreases as a line becomes less specific. Starter conflicts contribute to
   communications and are excluded from initiations. The act layer joins
   canonical speaker identity to the addressee. For a two-party call,
   `all` resolves to the counterpart.
2. **Limit what crosses into Python.** The run workspace holds candidate
   aggregates and measurement metadata. The default scope covers input seeds,
   accepted additions and one ring of contacts. Explicit `seeds` replaces the
   starting set for exploratory queries. Set `account` and `radius` for an ego
   network. In the repository, `_bound` checks counts before `fetchmany`.
   `GraphService._load` closes the workspace transaction before publishing
   through the configured DuckDB or PostgreSQL edge store. SQL aggregation
   runs in the scoped DuckDB workspace even with PostgreSQL edge storage.
3. **Keep scores reproducible.** The graph service hashes ordered edges,
   observations and timing inputs. The metric key includes the algorithm
   version, query and settings. The run's graph revision isolates cached
   results between rebuilds. `graph_communities` holds the default comms
   partition for downstream mention analysis. A separate cached distribution
   lets dossiers retrieve the exact account rank even below the displayed
   top N. Only summaries are returned to callers.
4. **Interpret direction cautiously.** In `hierarchy.py`, the regularized
   graph Laplacian and outgoing minus incoming strength define SpringRank.
   The reference statistic is the decrease in fitted energy. The null
   randomizes individual starter directions within each pair, or reverses
   unordered pair strengths for other weighted layers. The p-value includes
   a one-trial correction. Agony uses the same diagnostic as a warning.
   None of these measures establishes a manager or membership.
5. **Preserve uncertainty.** For full accounts, `visible_share` is one in the
   queried window. For partial accounts the true denominator is unknowable,
   so it is null. `in_scope_share` measures the fraction of observed
   communication involving another account in scope before pruning. The
   `lower_bound` flag applies to observed counts, never to a normalized score.

## Configuration

Export variables with the prefix `ORGMAP_GRAPH_` before starting the worker.

| Suffix | Default | Meaning |
|---|---:|---|
| MEMORY_MIB | 256 | Estimated Python graph budget, in addition to DuckDB and worker overhead |
| SMALL_GRAPH | 500 | Maximum nodes for NetworkX operations |
| MIN_CONVERSATIONS | 1 | Prune weaker links before loading, except endpoint links |
| RANDOM_SEED | 42 | Leiden, null simulations and sampled paths |
| ACCEPTED_WEIGHT | 0.5 | Restart weight relative to input seeds |
| DAMPING | 0.85 | Probability of following an edge in PageRank |
| NULL_TRIALS | 99 | Direction randomizations per significance estimate |
| SIGNIFICANCE | 0.05 | Flag weak directional structure above this p-value |
| REGULARIZATION | 0.000001 | SpringRank diagonal stabilization |
| SAMPLE | 64 | Large-graph betweenness source count |
| HITS_ITERATIONS, HITS_TOLERANCE | 1000, 0.00000001 | Power iteration limits |
| WORK_START, WORK_END | 9, 17 | UTC weekday interval, end excluded |
| WIDE_SPAN, DEEP_TREE | 12, 7 | Tree warning cutoffs |
| HIGH_RANK_FRACTION, WEAK_GROUP_SIZE | 0.25, 10 | Rank profile and small-group warning |

`top_n` defaults to 10 and caps at 100. Radius ranges from one to five.
Leiden defaults to resolution one. Stability uses five repetitions at
resolutions 0.5, 1 and 1.5. Agony defaults to six levels. Combined layers
sum input weights with configurable coefficients, all one by default.
Counts and durations in combined links are maxima across contributing
layers to avoid summing duplicate sessions. The `computers` alias selects
`endpoints`. Manager requests accept `managers` with `manager`, `report` and
`weight`, optional `units`, and `root_threshold` defaulting to zero.

The proposed act weights in `config/graph.toml` are initial assumptions.
Override them per job by supplying both `act_version` and `act_weights`
keyed by catalog ID. The workspace stores each immutable mapping in
`graph_act_weights`. A zero or absent weight excludes the act.

## Limits and checkpoint

The memory estimate is a guard, not a process memory limit. Solver workspace
and container overhead vary. Scope down before raising the budget, especially
for pair stability and branching. Heavy tools run in the worker process and
can also run synchronously through research calls. Keep one heavy job per
worker. Rebuild after changing time settings, accepted accounts, the selected
edge backend or extracted acts. Rebuilds invalidate run-local caches. Old edge
hashes may remain until retention cleanup.

Static checks and SQL binding against the empty application schemas were run.
No conversation data was supplied for algorithm validation, memory measurement,
ranking review or reproducibility checks on real accounts.
