# Decision history

## 2026-12-12 · 0.1 · Enforce package boundaries from the first import

A layer check alone permits a router to skip business logic and call a repository.
Pair it with direct-import restrictions and protected business packages. Keep
package initializers free of registrations so imports have no runtime side effects.

## 2026-12-12 · 0.1 · Pin tools as they enter the project

Use Python 3.12 and a locked uv development group for Ruff, mypy and Import Linter.
Adding all future dependencies now would enlarge the review and lock integrations
before we can verify them. Add runtime pins with their first implementation.

## 2026-12-12 · 0.2 · Pass scope explicitly

A process-wide organization or schema default could send concurrent work to the wrong
destination. OrganizationScope requires a nonblank text identifier and an explicit
test or prod environment. RunScope adds a required UUID. The future HTTP layer
can apply the documented test default before constructing a scope. Authorization,
database permissions and run filtering still need to be enforced separately.

## 2026-12-12 · 0.2 · Load settings at startup

Use Pydantic 2.14.4 and pydantic-settings 2.16.4. Loading at the composition root
will let API and worker processes validate independently without reading .env on
import. A separate password field keeps credentials out of a printable URL.

## 2026-12-12 · 0.2 review · Organization naming and shared types

Use OrganizationScope and organization_id for tenant identity. Keep aliases in
shared/types.py. Plain strings with a field validator preserve whitespace checks
for registry names without introducing a custom string type or trimming passwords.

## 2026-12-12 · 0.3 · Bound logging context and optional tracing

Use structlog 26.1.0 with a task-local context instead of global run identifiers.
Binding the entire scope together avoids retaining a previous run ID when the
next operation has only an organization. Permit reviewed fields by default, since
a list of forbidden keys would miss new payload names. Keep trace ownership
behind a protocol so disabling export requires no service-level branching.

## 2026-12-12 · 0.4 · Separate store contracts from backend selection

Small protocols let services depend on the operations they use. Generic row
parameters bind to Pydantic models as each domain is implemented. Streaming
reads avoid requiring all rows in memory. Version definitions belong to the
organization and environment. Runs will pin the versions they used.

A decorator registers provider classes without opening connections. Validate
both store support and capabilities, since transactional support alone cannot
guarantee safe job claims. Notifications stay optional to permit polling.
Read-only roles are declared separately for future SQL access.

Start with DuckDB for derived edges and their analytical reads. PostgreSQL is
the reference default for the other contracts until additional temporary
stores have volume ownership and recovery policies. This step writes no data.

## 2026-12-12 · 0.4 review · Centralize constants by scope

Import defaults and policies from shared/constants.py. Adapter capabilities and
dialects live in dal/repositories/constants.py. PostgreSQL connection policy
and named SQL statements live in dal/repositories/postgres/constants.py.
This keeps driver details out of shared code. Type aliases stay in shared/types.py.

## 2026-12-12 · 0.5 · Bound connection lifetimes

Pin SQLAlchemy 2.1.10, psycopg 3.3.10 and a PostgreSQL 16 Alpine image digest.
Use a restricted registry login instead of sharing the bootstrap administrator.
Create lazy pools per authorized route in each process. Bound waiting and by default disable
overflow so concurrency cannot silently multiply connections past each pool limit.

Bind search_path transaction-locally and verify database, login and effective
schema before exposing a connection. Session-level settings could leak between
borrowers. Search paths alone cannot prevent explicitly qualified access, so
database grants must enforce isolation. Registry loading and migrations follow
in step 0.6. Repository queries still need explicit run filters.

## 2026-12-12 · 0.5 review · Tunable pools and SQL resources

Expose maximum overflow and checkout pre-ping through validated settings.
Keep the previous defaults. Reject negative overflow because SQLAlchemy uses
-1 to allow unlimited overflow. Cache statement templates by file path so
transactions bind fresh parameters without reading the filesystem each time.
Include the sql directory with the application when building images.

## 2026-12-12 · 0.6.1 · Separate revision histories and shared coordination

Pin Alembic 1.20.1. Supply an open transaction and choose a version directory
by schema. The registry uses its own history. Test and prod share revision files
and record progress independently. A transaction-scoped PostgreSQL advisory
lock prevents two deployment processes from upgrading the same database at once.
A second attempt fails immediately and can be retried after transaction end.

Keep leases, queued jobs and small recovery checkpoints in the shared writable
PostgreSQL database. Independent DuckDB volumes cannot arbitrate ownership
across legs. A checkpoint must identify recoverable output or a replay point.
A lease does not by itself fence old writers from files.

The registry will hold organization routing. Repository configuration will
hold inbound API key digests and scopes, avoiding a database key table.
The trade-off is that revocations require a configuration rollout.

## 2026-12-12 · 0.6.1 review · Name the migration context explicitly

Alembic 1.20.1 loads env.py by filename in ScriptDirectory.run_env().
Keep that file as the entry point and put connection validation and schema
configuration in migration_context.py. Importing the runner does no database work.

## 2026-12-12 · 0.6.2 · Registry ownership

Use a separate migration login and a NOLOGIN reader role. The stable role
name keeps the SQL revision independent of the deployment's application login.
Grant SELECT on organizations for routing and on alembic_version for inspection.
The registry operator applies changes explicitly in a separate process.
Enable the bundled Pydantic mypy plugin so required environment fields retain
validation without requiring callers to supply passwords as constructor arguments.

## 2026-12-12 · Migration CLI

Extend the existing target-first command so deployment scripts keep working.
Use offline history commands for file review and require explicit organization
and schema selection for live access. Use separate organization credentials.
Downgrades share the database lock with upgrades and require an exact destination
or base plus an explicit destructive-action flag.

## 2026-12-12 · 0.6.3 · Organization migrations

Place operator commands in app/cli and keep the previous module as a forwarding
entry point. Reuse one SQL revision across schemas to prevent drift. Pass the
registered runtime login through Alembic and quote identifiers with psycopg.
Check effective privileges before commit so cross-environment access triggers
rollback of the DDL and grants.

## 2026-12-12 · 0.6.4 · Manual registration and runtime routing

Register disabled and verify both schemas with their runtime logins before
activation. A registry row lock serializes operator changes. A single insert
protects existing routes from accidental replacement by repeated commands.
Use libpq passfiles to avoid passing credentials through arguments or registry
rows. Reuse pools by endpoint and login while checking active status on every
lookup. A startup snapshot would leave replicas using stale routes after
disable. The cost is a registry round trip and dependency for each transaction.

## 2026-12-12 · Phase 0 · Execution and isolation

PostgreSQL row locks coordinate job and run ownership. A second lock on the shared filesystem serializes per-run DuckDB access. Recheck the lease under a row lock before publishing intermediate work. Expiration keeps final results and uses a longer recovery window after failures.

See [phase 0 review and manual checks](API.md).

## 2026-12-12 · Phase 1 · Canonical ingestion

Source bindings and cursors live in the run workspace. Each page commits with its cursor. Defer job creation while an operator attaches real source references.

See [phase 1 review and manual checks](phase1.md).

## 2026-12-12 · Phase 2 · Preparation

Generate stable per-conversation message tags and persist their mapping. Order extraction by UTC batch and time, while keeping pair pages bounded for research.

See [phase 2 review and manual checks](phase2.md).

## 2026-12-12 · Phase 3 · Graph evidence

Aggregate in the run workspace, select the publication backend at the composition root and tag every ranking with a revision. Treat incomplete observations as lower bounds.

See [phase 3 review and manual checks](phase3.md).

## 2026-12-13 · Phase 4 · Extraction

Pass one rendered conversation at a time to the model and commit its typed claims, evidence and segment acts together. Rebuild the graph after extraction to include acts.

See [phase 4 review and manual checks](phase4.md).

## 2026-12-13 · Phase 5 · Quote verification

Store the source slice and its offsets. Align within the conversation before applying fuzzy thresholds and a conservative independent regrade.

See [phase 5 review and manual checks](phase5.md).

## 2026-12-13 · Phase 6 · Entity resolution

Preserve mention clusters as hypotheses and keep matching signals separate from verdicts. Load optional spelling cleanup only when configured.

See [phase 6 review and manual checks](phase6.md).

## 2026-12-13 · Phase 7 · Research tools

Serve the same scoped evidence operations to HTTP clients and agents. Restrict query execution to reviewed statements with bounded results.

See [phase 7 review and manual checks](phase7.md).

## 2026-12-13 · Phase 8 · Agent execution

Persist checkpoints separately per schema and release worker ownership when a human decision is needed. Deep Agents 0.3.3 lacks a py.typed marker, so the type exception is restricted to imports from that package.

See [phase 8 review and manual checks](phase8.md).

## 2026-12-13 · Phase 9 · Assembly

Reconcile reviewed verdicts deterministically and persist snapshots with their evidence in PostgreSQL. A correction publishes only if its expected snapshot is still current.

See [phase 9 review and manual checks](phase9.md).

## 2026-12-13 · Phase 10 · Feedback and versioning

Select active versions from PostgreSQL at run creation. Reject client attempts to override server pins. Store reviewed ratings independently and gate promotions by environment.

See [phase 10 review and manual checks](phase10.md).

## 2026-12-13 · Phase 11 · Prompt optimization

Only an explicit optimization job can start a spending trial. Bind evaluation to reviewed labels and the same provider clients with persistent budget reservations. DSPy 3.5.0 uses GEPA.

See [phase 11 review and manual checks](phase11.md).

## 2026-12-13 · Phase 12 · Cornucopia Console

- Pin one API and environment per Node process. A runtime proxy allows
  the same bundle on both deployments and keeps backend routing out of
  browser controls. Production requires an explicit HTTPS destination.
- Resolve one organization per entered key. The selector lists only
  connections in the current tab. This avoids exposing the registry or
  keeping credentials in browser storage.
- Use creation time and UUID for run pagination. Publish observation
  badges alongside the existing JSON snapshot so review survives TTL
  cleanup. Read person details and flags at the displayed revision.
- Keep the Opik SDK behind the TraceReader interface. Check returned
  scope metadata even when the upstream query contains filters.
- Retain the existing Python namespace and environment prefixes for
  deployment compatibility. Cornucopia is the product and API display name.

See [Phase 12](phase12.md).

## 2026-12-13 · Keyless run submission and external access control

This supersedes the API key decisions in Phases 0 and 12. The operator
controls access at the infrastructure boundary. Both the console proxy and
the API need that protection. Preserve separate PostgreSQL logins and
schema checks. A trusted upstream reviewer identifier provides attribution
without requiring each client to manage an application key.

Use an exact active organization name for one-request submissions. Reject
ambiguous names so the caller can explicitly choose a registered ID. Pin
the API environment per deployment where test and production are separate.
One submission queues work in one environment. Store the source references
in the initial job transaction so a worker can retry binding them without a
gap between run creation and scheduling.

## 2026-12-13 · Dynamic research delegation and model capacity

A fixed list of specialists cannot anticipate every evidence question. Keep the
assigned specialist responsible for the verdict and let all research roles
delegate focused read-only work. Use the existing LangGraph checkpointer and
a run-local DuckDB ledger. Share one cap across descendants. A waiting parent
must never occupy the last active slot. Store the transcript cursor in the worker
input and carry a rolling report so a long conversation fits in small calls.

Measure actual requests at the model gateway so tool definitions and internal
summarization are included. Use the serving tokenizer for Gemma to avoid local
template drift. Use dedicated registry session locks so the two legs share
capacity without holding an organization transaction during network inference.
Keep direct quote checks and withhold the original confidence and rationale
during critique to reduce anchoring when all roles use the same model.

## 2026-12-13 · Orchestrator chart and portable evidence

- Centralize SQL under shared by dialect and feature. File moves preserve SQL
  contents and revision IDs. Python adapters still bind parameters. Centralize
  tool declarations and agent guidance in `shared/agent_config` while execution
  remains in the service layer to preserve dependency direction.
- Let the orchestrator select reporting lines after research. Confidence weights
  could turn an alternative without its own quote into a published edge. Require
  an accepted verdict per edge and validate coverage and cycles independently.
  Bounded batches trade a global view for smaller model requests.
- Keep source spans, timestamps, catalog labels and choices with the run revision.
  A self-contained HTML file includes a scalable image and prints without a
  document service. Rendering on demand avoids storing duplicate artifacts and
  keeps delivery independent of workspace retention.

## 2026-12-13 · Mention coverage and research inspection

Keep every verified mention cluster in the report. A frequency cutoff would
hide rare references, and repeated names alone cannot establish identity.
Use the current cluster links and approved person merges, preserve query rounds
per account and publish a separate mention table with exact source spans.
Keep unverified, rejected and working evidence in the expiring workspace.
Read it through fixed paginated queries. Store final mention evidence with the
existing per-run PostgreSQL snapshot to survive cleanup without another table.
