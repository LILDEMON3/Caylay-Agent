# Deploy or move Cornucopia

Use this guide for an external PostgreSQL service, a VM, containers or OpenShift.
For an existing installation, start with [upgrades and moves](#upgrades-and-moves).
For the local Docker registry, use [the local runbook](RUNBOOK.md) in place of
step 2. The same organization setup and application checks apply.

## 1. Prepare the release

Use Python 3.12, uv and Node 22+ or build the two images from the release checkout.
The following commands assume a shell at the repository root. In the backend
image use `python` in place of `.venv/bin/python`. Run the database commands
from an operator host or one-off Job that can reach the databases.

```sh
uv sync --locked --no-dev --no-install-project
docker build -t cornucopia-api:review .
docker build -t cornucopia-ui:review orgmap/presentation/web
.venv/bin/python -m orgmap.app.cli.migrate registry heads
.venv/bin/python -m orgmap.app.cli.migrate organization heads
```

Use immutable release tags in production. The backend image runs the API,
worker, migration CLI and cleanup as separate processes. The UI uses Node.
PostgreSQL 16 and psql 16 were used for the commands below. Choose one registry
database and a **different database per organization**. Each organization
database has separate `test` and `prod` schemas, runtime logins and revision
tables. Both production legs use the same databases.

Allow TCP from each API, worker, cleanup and operator deployment to the
database hosts on their actual ports. Use the PostgreSQL service endpoint,
independent of the HTTP GSLB. Configure libpq TLS, for example
`PGSSLMODE=verify-full` and `PGSSLROOTCERT` pointing to a trusted mounted CA.
Use connections that preserve sessions for advisory locks and checkpoints.

Set the following **non-secret** variables to your own values. Use simple
lowercase database and role names. Avoid reusing roles across organizations.

```sh
export ORGMAP_REGISTRY_HOST='<registry DNS name>' ORGMAP_REGISTRY_PORT=5432
export ORGMAP_REGISTRY_DATABASE=orgmap_registry ORGMAP_REGISTRY_USER=orgmap_runtime
export ORGMAP_MIGRATOR_USER=registry_operator
export ORG_ID='<stable organization ID>' ORG_NAME='<registered display name>'
export DB_HOST='<organization database DNS name>' DB_PORT=5432
export DB_NAME='<organization database>' TEST_USER='<test role>' PROD_USER='<prod role>'
export ORGMAP_ORGANIZATION_MIGRATOR_USER='<organization schema owner>'
```

Supply authentication via your deployment's secret mechanism. The settings
are read separately by each process. Keep database passwords out of command
lines, image layers, manifests in source control and browser settings.

| Process | Credentials |
| --- | --- |
| Registry upgrade and registration | `ORGMAP_MIGRATOR_USER`, `ORGMAP_MIGRATOR_PASSWORD` |
| Registry reads, including organization migrations | `ORGMAP_REGISTRY_USER`, `ORGMAP_REGISTRY_PASSWORD` |
| Organization migrations and agent setup | `ORGMAP_ORGANIZATION_MIGRATOR_USER`, `ORGMAP_ORGANIZATION_MIGRATOR_PASSWORD` |
| Registration, activation and checks | Operator and reader as applicable, plus access to both runtime logins |
| API, worker and cleanup | Registry reader and the runtime login for the intended scope |

Runtime organization passwords come from libpq. Set `PGPASSFILE` to an
owner-readable file with mode 0600, one line per actual login in
`host:port:database:username:password` format. Match the registered host exactly.
Leave `PGPASSWORD` unset. On OpenShift, an init container can copy a read-only
Secret to a private volume owned by the pod UID and set the permissions.
See [configuration](CONFIG.md#organization-runtime-logins). Keep operator
credentials out of serving pods. The activation command needs both logins.

## 2. Create the registry once

For **new** infrastructure, use a database administrator with permission to
create roles, databases and schemas. Set `REGISTRY_ADMIN` and `ORG_ADMIN` to
your DBA login names. Use the provider's maintenance database if it differs
from `postgres`. The scripts create roles without passwords. Set authentication
before the application connects, using the service's credential manager or
psql's interactive `\password role_name`. The scripts reconnect as the DBA.

```sh
psql -X -h "$ORGMAP_REGISTRY_HOST" -p "$ORGMAP_REGISTRY_PORT" -U "$REGISTRY_ADMIN" \
  -d postgres -f orgmap/shared/sql/postgres/bootstrap/registry.psql
```

Provision authentication for the registry operator and reader. Then run

```sh
.venv/bin/python -m orgmap.app.cli.migrate registry upgrade
.venv/bin/python -m orgmap.app.cli.migrate registry current
```

Expect `r0002_base (head)` at this release. The registry contains
`public.organizations`, `public.base_versions` and `public.alembic_version`.

The [registry script](../orgmap/shared/sql/postgres/bootstrap/registry.psql)
and [organization script](../orgmap/shared/sql/postgres/bootstrap/organization.psql)
are one-time psql programs. They stop on errors. Database creation commits
separately, so inspect partial state before retrying. On managed services
that provision databases or roles for you, have the DBA apply only the
missing operations and equivalent grants. The group `orgmap_registry_reader`
must exist with effective inheritance for the registry reader. The registry
operator needs USAGE and CREATE on public. Avoid blanket grants to PUBLIC.

## 3. Create and register each organization

On the organization server, create the database and two schemas. Provision
authentication for the three new logins after this command.

```sh
psql -X -h "$DB_HOST" -p "$DB_PORT" -U "$ORG_ADMIN" \
  -d postgres -f orgmap/shared/sql/postgres/bootstrap/organization.psql
```

The organization migrator must own both schemas. The runtime logins initially
need CONNECT, with no cross-schema privileges. Alembic grants table access.
Store the exact endpoint that both legs and the operators can reach.

```sh
.venv/bin/python -m orgmap.app.cli.organizations register \
  --id "$ORG_ID" --name "$ORG_NAME" --host "$DB_HOST" --port "$DB_PORT" \
  --database "$DB_NAME" --test-user "$TEST_USER" --prod-user "$PROD_USER"
.venv/bin/python -m orgmap.app.cli.organizations list
```

A new route is disabled. Registration records its location. It creates no tables.

## 4. Create tables and checkpoints, then enable

Run the following commands first with `ENV=test`. Review the revision, then
repeat the whole block with `ENV=prod`. Migrate once per database and schema,
independent of the number of serving legs.

```sh
ENV=test
.venv/bin/python -m orgmap.app.cli.migrate organization upgrade --id "$ORG_ID" --env "$ENV"
.venv/bin/python -m orgmap.app.cli.agent_storage --id "$ORG_ID" --env "$ENV"
.venv/bin/python -m orgmap.app.cli.migrate organization current --id "$ORG_ID" --env "$ENV"
```

Expect `o0004_optimization (head)` for each schema. The second command
installs LangGraph's checkpoint and store tables and grants checkpoint access.
Alembic alone does not perform this step. Both setup operations can be repeated
at the same version. Then enable and verify both runtime logins.

```sh
.venv/bin/python -m orgmap.app.cli.organizations enable --id "$ORG_ID"
.venv/bin/python -m orgmap.app.cli.organizations check --id "$ORG_ID" --env test
.venv/bin/python -m orgmap.app.cli.organizations check --id "$ORG_ID" --env prod
```

### Open and inspect PostgreSQL tables

Connect in psql, or use the same host, port, database, login and TLS settings
in a database IDE. Select the correct schema before opening a table.

```sh
psql -X -h "$ORGMAP_REGISTRY_HOST" -p "$ORGMAP_REGISTRY_PORT" \
  -U "$ORGMAP_REGISTRY_USER" -d "$ORGMAP_REGISTRY_DATABASE" -c '\dt public.*'
psql -X -h "$DB_HOST" -p "$DB_PORT" -U "$TEST_USER" -d "$DB_NAME"
```

Inside the second session use the read-only commands below. For production,
reconnect as `$PROD_USER` and substitute `prod` for `test`. The application
registry password variable is independent of psql's password prompt or passfile.

```sql
\conninfo
\dt test.*
\d test.tree_snapshots
SELECT version_num FROM test.alembic_version;
SELECT run_id, status, created_at FROM test.runs ORDER BY created_at DESC LIMIT 10;
SELECT run_id, snapshot_id, ordinal FROM test.tree_snapshots ORDER BY ordinal DESC LIMIT 10;
\q
```

| Data | Tables or location |
| --- | --- |
| Jobs and recovery | `runs`, `jobs`, `run_leases`, `run_checkpoints`, LangGraph checkpoint tables |
| Final results | `tree_snapshots` includes original IDs, decisions, saved mentions, quotes and the chart per revision |
| Policies and cleanup | `retention_policies`, `cleanup_tasks`, temporary `graph_edges` |
| Review and optimization | `ratings`, `versions`, `version_events`, `optimization_runs` |
| Transcripts, raw claims, working findings and tasks | Per-run DuckDB volume. Use the console's Evidence page while retained |

## 5. Deploy the application

Set the registry variables, passfile and `ORGMAP_WORKSPACE_ROOT` on every
backend process. Give the API, workers and cleanup pods a shared persistent
mount with reliable cross-host file locks, atomic renames and coherent writes.
Check the storage provider's guarantees before using both legs. Independent
local disks cannot resume the same in-flight workspace after failover.

| Component | Test | Production |
| --- | --- | --- |
| API | `ORGMAP_API_ENV=test` | `ORGMAP_API_ENV=prod` on both legs |
| Worker | `ORGMAP_WORKER__ENV=test` | `ORGMAP_WORKER__ENV=prod` on both legs |
| UI | `UI_ENV=test`, `BACKEND_URL` set to the test API origin | `UI_ENV=prod`, `BACKEND_URL` set to the HTTPS GSLB origin |

Configure [worker sources](phase1.md) using `INGEST_HTTP` or mounted
`INGEST_ROOT`. Set [model endpoints and context limits](phase8-1.md#configure-the-inference-server)
for extraction, research and checking. The HTTP gateway must control access
to both services and replace any forwarded identity header. Cornucopia
requires no application API key. Protect evidence downloads like transcripts.

Run these as separate processes. In OpenShift use the backend image for
the first two commands and a separate frontend image with `node server.mjs`.

```sh
.venv/bin/python -m uvicorn orgmap.app.api:create_app --factory --host 0.0.0.0 --port 3010 --no-access-log
.venv/bin/python -m orgmap.app.worker
cd orgmap/presentation/web && npm ci && npm run build && npm start
```

Set `UI_HOST=0.0.0.0` in a container. The UI uses port 3000 by default.
Keep `/api/v1` out of `BACKEND_URL`. Verify API `/api/v1/health` on each
leg and through the proxy, UI `/healthz`, and `/api/v1/organizations`.
Check the environment badge and run one authorized [real test run](API.md).
Health alone does not exercise agent storage or the model. Validate
[the evidence and report](phase9.md#manual-review-with-real-data).

Schedule `python -m orgmap.app.cli.cleanup --env test` and its `prod`
equivalent as separate CronJobs after [reviewing retention](CONFIG.md#external-postgresql-and-openshift-cleanup).
Use the backend image, shared volume, registry settings and the relevant
runtime login. The CronJob connects directly to external PostgreSQL.

## Upgrades and moves

**Upgrade in place.** Back up the registry, each organization database and
the shared workspace at a consistent point. Drain workers and stop submissions
and scheduled cleanup. Finish old runs with their pinned code if the research
fingerprint changed. Compare `current` with `heads` using the [migration CLI](MIGRATIONS.md).
Apply step 2's registry upgrade and step 4's per-schema upgrades and checkpoint
setup. Skip fresh bootstrap and registration. Verify each schema, deploy
compatible processes, check real data and resume traffic. Never edit an applied
revision or clear a run fingerprint to force a resume.

**Move to new hosts.** Plan a cutover with the DBA. Provision matching roles
and empty destination databases, preserving ownership and grants. Use managed
snapshots or a consistent PostgreSQL backup, for example `pg_dump -Fc`
per database followed by `pg_restore --exit-on-error` to each empty destination.
Role definitions and passwords need separate provisioning. Avoid creating tables
before restoring a backup that includes schema DDL. Copy the shared workspace
with writers stopped, including the same relative paths, if active runs must
resume. Preserve organization IDs, both environment schemas, UUIDs, versions
and checkpoints. Restoring final results alone cannot recover in-flight work.

If addresses change, update registry routing under DBA change control with
traffic stopped. Registration rejects duplicate IDs. Verify old endpoints
are unreachable from the new workers, check DNS, TLS names, passfiles and
GSLB origins, and run the migration and validation steps above before moving
traffic. Keep the old stack quiescent until the new stack passes checks.
If validation fails before writes resume, route back to the intact prior
stack. After new writes, reconcile or restore a consistent backup before
switching back. Avoid running two independent writable copies.

### Common failures

- **Wrong schema or missing tables** — Verify the registered database, both
  migration heads, owner, schema privileges and the separate agent setup step.
- **Access denied** — Check passfile ownership, exact hostname and port,
  role inheritance and the selected environment. Check connectivity from the pod.
- **No organizations** — Check the registry endpoint, registration status
  and both runtime checks. A newly registered route starts disabled.
- **Workspace missing** — Check stage progress, TTL, mount identity and locking
  on both legs. Use the saved revision for historical mention evidence.
