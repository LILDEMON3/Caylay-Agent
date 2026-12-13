# Phase log

## 2026-12-12 · Phase 0 in progress · Step 0.1 approved

Created the tiered package layout, locked development tools and lint command.
Run `make lint` from the project root. Expect Ruff formatting and lint checks to
pass, mypy to report no issues, and Import Linter to keep four contracts.
There are no application imports or running services at this checkpoint.

## 2026-12-12 · Phase 0 in progress · Step 0.2 approved

Added validated process settings, an explicit configuration exception and immutable
organization and run scopes. Run `make lint` and the [manual settings check](CONFIG.md).
The API and worker are still pending. Step 0.3 covers logging and tracing interfaces.

## 2026-12-12 · Phase 0 in progress · Step 0.3 approved

Added structured stdout events, scoped identifiers and a tracing interface with
a disabled implementation. External Opik export and startup wiring are pending.
Run `make lint` and try this from the project root after installing dependencies.

```sh
.venv/bin/python - <<'PY'
import structlog
from orgmap.shared.config import load_settings
from orgmap.shared.logging import configure_logging, log_context
from orgmap.shared.tracing import DisabledTracer

settings = load_settings()
configure_logging(settings.log_level, allow_transcripts=settings.log_transcripts)
log = structlog.get_logger()
with DisabledTracer().span("configuration") as trace_id:
    with log_context(stage="configuration", trace_id=trace_id):
        log.info("settings.loaded", outcome="success")
log.info("review.complete")
PY
```

At the default INFO level, expect two JSON lines. Only the first has a stage.
Neither has a trace ID because the disabled exporter creates no trace.

## 2026-12-12 · Phase 0 in progress · Step 0.4 approved

Defined ten store protocols and a separate analytics reader, registered backend
descriptions and added a configuration preflight. Run `make lint` and then
inspect the plan from the project root.

```sh
.venv/bin/python - <<'PY'
from orgmap.app.container import plan_storage
from orgmap.shared.config import load_settings

for store, backend in plan_storage(load_settings()).items():
    print(store, backend.dialect)
PY
```

With the defaults expect ten lines. Edges use duckdb and the other nine use
postgresql. To see an intentional failure without modifying the local settings,
run the following command.

```sh
ORGMAP_STORES__QUEUE=duckdb .venv/bin/python -c 'from orgmap.app.container import plan_storage; from orgmap.shared.config import load_settings; plan_storage(load_settings())'
```

Expect a ConfigurationError reporting the missing row lock capability.
These checks operate on declarations. No database drivers or connections are
involved. Step 0.5 will introduce local PostgreSQL and connection management.

## 2026-12-12 · Phase 0 in progress · Step 0.5 approved

Centralized constants and added local Compose, limited registry login,
bounded connection pools, trusted organization routes and transaction-local
schema selection. See the [manual PostgreSQL demo](RUNBOOK.md).

Verified live registry access, session reuse after rollback and restoration
of search_path on PostgreSQL 16.16. There are no organization databases in
this environment yet. Cross-organization and cross-schema isolation still
need live verification. No migrations or organization provisioning ran.

## 2026-12-12 · Phase 0 · Step 0.5 review changes

Moved both routing statements to postgres/sql and exposed pool controls.
Verified rollback and two simultaneous live registry checkouts with a pool
size of one and one overflow slot. Negative overflow was rejected.
See [configuration](CONFIG.md) and the [manual demo](RUNBOOK.md).

## 2026-12-12 · Step 0.6 · DDL proposed for review

See [the schema draft](SCHEMA.md). No migrations have been implemented or applied.

## 2026-12-12 · Step 0.6.1 approved

Alembic can inspect the registry and select the two revision histories.
Run `make lint` and the [registry inspection](RUNBOOK.md#inspect-migration-history).
Confirmed an incorrect schema was rejected. Directly exercised the advisory
lock SQL across concurrent registry transactions. The empty upgrade path left
the registry unchanged. No revision files exist yet. Step 0.6.2 adds the
organizations table and registry grants.

Step 0.6.1 review moved Alembic context handling to migration_context.py.
The standard env.py entry point delegates to run_schema_command().

## 2026-12-12 · Step 0.6.2 ready for review

Applied r0001_organizations twice on the local registry. The second upgrade
kept the same revision. The runtime login read the empty table and PostgreSQL
denied a zero-row UPDATE. See the [registry upgrade](RUNBOOK.md#registry-upgrade)
for setup, invocation and inspection. No organization databases were provisioned.

## 2026-12-12 · Step 0.6.2 approved · Migration CLI review

See [CLI commands](MIGRATIONS.md). Verified registry history, heads, current and
an idempotent upgrade on local PostgreSQL. Generated revisions in temporary copies.
Verified rejection of incomplete rollback and organization arguments. No live
downgrade ran. No organization was available for live organization operations.

## 2026-12-12 · Step 0.6.3 ready for review

Moved the [migration CLI](MIGRATIONS.md) to orgmap.app.cli.migrate and added
o0001_run_storage. On a disposable PostgreSQL 16 instance, upgraded empty
test and prod schemas independently, repeated upgrades, checked read access
and cross-schema denials, and rolled back a downgrade. A mismatched role caused
the migration transaction to roll back. No organization records were created.
Registry-backed end-to-end verification awaits manual registration.

## 2026-12-12 · Step 0.6.3 approved · Step 0.6.4 ready for review

Added the [organization CLI](ORGANIZATIONS.md) and registry-backed runtime
routing. Run `make lint` and the guide's inspection commands. Local PostgreSQL
prepared all five new statements. The CLI listed zero organizations and the
registry remained at r0001_organizations. No organization rows were inserted.
Activation and cross-organization verification await real provisioned databases.

## 2026-12-12 · Phase 0 · Execution and isolation

Locked lint passed. FastAPI health returned ok from the local registry. Applied empty registry, test and prod schemas in an isolated PostgreSQL 16 instance and verified both runtime grants. Prepared 32 PostgreSQL statements and four DuckDB edge queries. The live registry has no organizations. Queue processing and cross-organization checks require operator-supplied data.

See [phase 0 review and manual checks](API.md).

## 2026-12-12 · Phase 1 · Canonical ingestion

OpenAPI lists 12 paths. The locked environment passed lint. Source replay, restart and direction reconciliation still need user exports.

See [phase 1 review and manual checks](phase1.md).

## 2026-12-12 · Phase 2 · Preparation

Locked lint and OpenAPI generation passed with 16 paths. Chronological replay awaits real sessions.

See [phase 2 review and manual checks](phase2.md).

## 2026-12-12 · Phase 3 · Graph evidence

All four import rules, Ruff and mypy passed. Real rankings and memory bounds still need representative inputs.

See [phase 3 review and manual checks](phase3.md).

## 2026-12-13 · Phase 4 · Extraction

Locked lint passed and FastAPI generated 17 paths. Live extraction and cache reuse require a model endpoint and real conversations.

See [phase 4 review and manual checks](phase4.md).

## 2026-12-13 · Phase 5 · Quote verification

Locked lint passed. No real evidence or checker endpoint was available for a regrade.

See [phase 5 review and manual checks](phase5.md).

## 2026-12-13 · Phase 6 · Entity resolution

Lint and schema binding passed. Real candidate recall remains unevaluated.

See [phase 6 review and manual checks](phase6.md).

## 2026-12-13 · Phase 7 · Research tools

OpenAPI generated 21 paths and lint passed. A full review against real evidence is still pending.

See [phase 7 review and manual checks](phase7.md).

## 2026-12-13 · Phase 8 · Agent execution

The PostgreSQL saver and store initialized in both empty schemas. Lint and OpenAPI passed. No provider calls or approvals were simulated.

See [phase 8 review and manual checks](phase8.md).

## 2026-12-13 · Phase 9 · Assembly

Lint, 25 OpenAPI paths and migration o0002_results on both empty runtime schemas passed. No real verdicts were supplied.

See [phase 9 review and manual checks](phase9.md).

## 2026-12-13 · Phase 10 · Feedback and versioning

Lint and 36 API paths passed. Applied registry r0002_base and organization o0003_feedback to isolated PostgreSQL. No production promotion was performed.

See [phase 10 review and manual checks](phase10.md).

## 2026-12-13 · Phase 11 · Prompt optimization

All 220 Python sources passed type checking and the API published 38 OpenAPI paths. Applied o0004_optimization to both isolated schemas. No model calls, trials, or promotions were run.

See [phase 11 review and manual checks](phase11.md).

## 2026-12-13 · Phase 12 · Cornucopia Console

A standalone React console supports scoped organization switching, run history,
monitoring, evidence review, ratings, corrections, traces and version control.
Start the API and follow the [local demo and deployment guide](phase12.md).
Type checking, architecture checks, clean UI builds, empty-schema SQL and
local connectivity passed. Live organization review, Opik and GSLB checks
require configured infrastructure and real runs.

## 2026-12-13 · Keyless HTTP and console follow-up

The [HTTP guide](API.md) covers immediate submission by organization name
or ID and the explicit deferred workflow. The console lists active
organizations and can submit a run. Deployment access replaces client
keys. See [OpenShift cleanup](CONFIG.md#external-postgresql-and-openshift-cleanup)
for external registry, organization database and volume requirements.

The local registry returned an empty list in both environments. The pinned
production API rejected a test request. The UI compiled and the API exposed
45 paths. No real organization or input data was available for a live job.

## 2026-12-13 · Phase 8.1 · Delegation and context management

[Setup and manual review](phase8-1.md) covers custom read-only helpers,
conversation summaries, shared budgets, evidence checks, recovery, parallel
extraction and manager reviews. Run `make lint` and start the API using the
[HTTP guide](API.md).

Local checks covered formatting, typing, import boundaries, DuckDB empty-schema
query planning, competing PostgreSQL sessions, byte-based prompt limits and the
running API health and OpenAPI routes. No organization, transcripts or model
endpoints were configured. Live Gemma tool use, exact token counts, throughput
and cross-leg worker recovery remain deployment checks.

## 2026-12-13 · Orchestrator review and evidence report

Moved 264 existing SQL files without changing their contents. Added four
DuckDB queries and a PostgreSQL registry lookup. Grouped the agent configuration.
The final research pass chooses quoted reporting lines. Cornucopia offers a
revision-specific HTML document and SVG. [Manual review](phase9.md#manual-review-with-real-data)
includes checking quotes and corrections before and after workspace expiry.

Local checks covered Python lint, types and layer contracts, the TypeScript
build, all 11 assembly statements on an empty DuckDB schema, PostgreSQL registry
connectivity and query planning, API OpenAPI media types, console forwarding
and environment rejection. No organizations were registered. A live model run
and visual inspection of populated downloads still require real source data.

## 2026-12-13 · Mentions, evidence and deployment

[Review instructions](phase12.md#evidence-and-mentions) cover the published
mention table and 18 temporary research datasets. [Deployment](DEPLOYMENT.md)
covers PostgreSQL setup, upgrades, table inspection and host moves.

Ran both fresh bootstrap scripts on a disposable PostgreSQL 16 cluster. Applied
the registry and both schema histories, installed agent storage and repeated
setup. Both runtime roles passed the schema checks and the empty mention
read. Checked 13 assembly statements and 18 evidence reads against empty
DuckDB tables. The console build, API and proxy health checks passed. No real
organizations, source transcripts or inference service were available for
populated report review or actual failover testing.
