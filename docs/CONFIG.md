# Process settings

Call `load_settings()` from the project root. Process environment values override
the optional local `.env`, which overrides defaults. The loader rejects unknown
`ORGMAP_` keys in that file. It ignores unrelated keys and unknown process variables.
Use `.env.example` as a reference. Keep credentials out of source control.

| Variable | Default | Meaning |
|---|---|---|
| `ORGMAP_REGISTRY_HOST` | `127.0.0.1` | Registry host as seen from the process. Override for containers. |
| `ORGMAP_REGISTRY_PORT` | `5432` | TCP port from 1 through 65535 |
| `ORGMAP_REGISTRY_DATABASE` | `orgmap_registry` | Registry database name |
| `ORGMAP_REGISTRY_USER` | `orgmap` | Registry login |
| `ORGMAP_REGISTRY_PASSWORD` | unset | Optional password, excluded from settings dumps and repr |
| `POSTGRES_PASSWORD` | unset | Local Compose bootstrap administrator only |
| `ORGMAP_POOL_SIZE` | 3 | Positive number of retained connections per pool |
| `ORGMAP_POOL_MAX_OVERFLOW` | 0 | Extra connections allowed under load. Negative values are rejected. |
| `ORGMAP_POOL_PRE_PING` | true | Check pooled connections for stale sessions before reuse |
| `ORGMAP_POOL_TIMEOUT_S` | 10 | Positive wait limit for a free connection in seconds |
| `ORGMAP_CONNECT_TIMEOUT_S` | 5 | PostgreSQL connection timeout in seconds, minimum 2 |
| `ORGMAP_LOG_LEVEL` | `INFO` | One of DEBUG, INFO, WARNING or ERROR |
| `ORGMAP_LOG_TRANSCRIPTS` | `false` | Permit transcript text only in DEBUG events |

Local Compose requires both passwords. See the [runbook](RUNBOOK.md).
Neither an organization nor a run can be selected through these settings.

Budget connections per server across both legs. Each process has one registry
pool and one pool per configured organization and environment. Engines open
connections lazily. The upper bound for a single server is (pool size + maximum overflow) times
the total number of pools targeting it across all processes. Reserve capacity
for migrations, administrators and overlapping replicas during deployments.
The local defaults are unmeasured for production.

## Manual check

After `make lint`, run from the project root

```sh
.venv/bin/python -c 'from orgmap.shared.config import load_settings; print(load_settings())'
ORGMAP_REGISTRY_PORT=0 .venv/bin/python -c 'from orgmap.shared.config import load_settings; load_settings()'
```

The first command shows the current non-secret fields. The second intentionally
exits with a `ConfigurationError` naming the port. It changes only that invocation.

## Logging policy

Call `configure_logging(settings.log_level, allow_transcripts=settings.log_transcripts)`
once per process. Only application events sent through structlog use these filters.
Use constant event names and short, controlled codes for outcomes and reasons.
Never put raw text, URLs, secrets or exception messages in those fields.

Allowed event fields are `event`, `duration_ms`, `outcome`, `attempt`, `error_type`
and `reason_code`. A `transcript` string requires explicit opt-in and a DEBUG
event. Extra fields are discarded. The logger adds UTC time, level and bound
identifiers. Each `log_context` replaces the complete context for its duration,
so pass the scope again when entering a nested operation that needs it.

## Store selection

Set individual variables in the environment or the local `.env`. The double
underscore separates the settings group from its field. Backend names are
case-sensitive. The complete list is in `.env.example`.

| Setting | Default | Required capability |
|---|---|---|
| `ORGMAP_STORES__RAW_PAYLOADS` | postgres | Store support |
| `ORGMAP_STORES__CONVERSATIONS` | postgres | Store support |
| `ORGMAP_STORES__SEGMENTS` | postgres | Full-text search |
| `ORGMAP_STORES__EDGES` | duckdb | Transactions |
| `ORGMAP_STORES__CLAIMS` | postgres | Store support |
| `ORGMAP_STORES__QUEUE` | postgres | Transactions and row locking |
| `ORGMAP_STORES__BOARD` | postgres | Store support |
| `ORGMAP_STORES__VERSIONS` | postgres | Transactions |
| `ORGMAP_STORES__RATINGS` | postgres | Store support |
| `ORGMAP_STORES__AUDIT` | postgres | Store support |

The composition root resolves the complete plan before opening resources.
PostgreSQL is the reference target for all ten stores. DuckDB currently declares
edge storage only. Edge analytics follow the edge backend to avoid reading a
different database. Changing configuration does not migrate existing data.
These declarations describe the adapter targets. Live connections, permissions
and volume access still need verification when the adapters are implemented.

## HTTP access

The application accepts requests without client API keys. Remove the obsolete
`ORGMAP_API_KEYS_FILE` setting from any copied dotenv file. The API and the
console proxy must both sit behind your access controls. Anyone who can reach
either endpoint can list active organizations, access transcripts and request
work or edits. The API enforces active database routing and run scope.
It relies on the gateway to authorize callers, including organization access.

Set `ORGMAP_API_ENV=test` on the test API and `ORGMAP_API_ENV=prod` on both
production legs. This sets the default and rejects conflicting query parameters.
Without a pin, direct requests select `?env=test` or `?env=prod` and default to
test. Set `ORGMAP_WORKER__ENV` and `UI_ENV` independently to match the intended
deployment. Restart the processes after changing their settings.

For individual ratings, tool ownership and version history, have a trusted
gateway overwrite `X-Forwarded-User` with a stable reviewer identifier. The
console proxy forwards this field. It is attribution only. Missing identities
share the `anonymous` actor. PostgreSQL logins, upstream provider credentials
and stage idempotency keys are independent of this change.

## Registry migration login

Only the operator command loads `ORGMAP_MIGRATOR_USER` and
`ORGMAP_MIGRATOR_PASSWORD` from its environment or the ignored `.env.migrate`
file. Both are required. Use a separate login from `ORGMAP_REGISTRY_USER`.
The database address and pool settings come from the existing configuration.
Keep these credentials out of the API and worker deployments.

## Organization migration login

Set `ORGMAP_ORGANIZATION_MIGRATOR_USER` and
`ORGMAP_ORGANIZATION_MIGRATOR_PASSWORD` in the operator process environment.
The CLI reads the endpoint and runtime login names from the registry.

## Organization runtime logins

For password authentication, export `PGPASSFILE` in the process environment
pointing to a PostgreSQL passfile outside the repository. libpq reads the
first matching line in `host:port:database:username:password` format. Use
one exact entry per login, matching the registered host. Escape colons and
backslashes with a backslash. On Linux, keep the file readable by the process
owner only, with mode 0600. Leave `PGPASSWORD` unset so a global password
does not override per-login selection. The app's dotenv loader handles
ORGMAP settings only. See [registration](ORGANIZATIONS.md) for validation.

## External PostgreSQL and OpenShift cleanup

A CronJob starts a pod from the backend image. The pod connects over TCP
directly to PostgreSQL, independently of the UI, API and GSLB. It can run
on a different server from the database.

1. Supply `ORGMAP_REGISTRY_HOST`, `ORGMAP_REGISTRY_PORT`,
   `ORGMAP_REGISTRY_DATABASE`, `ORGMAP_REGISTRY_USER` and
   `ORGMAP_REGISTRY_PASSWORD` using the same runtime settings as the worker.
   Use a resolvable external hostname. The Compose hostname `postgres`
   applies only on the local Compose network.
2. Allow pod DNS resolution and outbound TCP to the registry and every active
   organization's registered host and port. Allow the cluster egress addresses
   on the PostgreSQL side, including firewall and PostgreSQL access rules.
   Mount the same runtime passfile and any required TLS CA as the worker.
   For certificate verification use `PGSSLMODE=verify-full` and
   `PGSSLROOTCERT` pointing to the CA file.
3. Mount the worker's shared persistent volume at `ORGMAP_WORKSPACE_ROOT`
   with permission to remove expired run directories. Both legs and the job
   must see the same files. A separate local volume could cause cleanup
   to mark files as removed even when they still exist on the other leg.
4. Schedule one CronJob per environment for the shared installation. Set
   `concurrencyPolicy: Forbid` on each and run
   `python -m orgmap.app.cli.cleanup --env test` or use `--env prod`.
   There is no need to run a CronJob on the PostgreSQL host.
   To check connectivity without expiring data, run
   `python -m orgmap.app.cli.isolation "$FIRST_ORG_ID" "$SECOND_ORG_ID"`
   from a diagnostic pod with access to two active organizations and both
   schemas. The cleanup command itself performs real deletions.

## Run volume and expiry

Mount the same persistent filesystem at `ORGMAP_WORKSPACE_ROOT` for the API,
workers and cleanup job on both legs. Require cross-host POSIX file locking
and coherent rename/write semantics. Confirm both with your storage provider
before enabling multiple nodes. Local default is `./run-data`. A hash of the
organization ID, the environment and run UUID select an independent database.
One process at a time opens each run database. Different runs can proceed in
parallel. SQL transactions hold the file lock. Network calls should occur after
releasing it. Maximum lock wait is 30 seconds. The defaults for DuckDB are two
threads and 512 MB per connection plus Python and graph allocations.

Schedule the following command from a CronJob separately for test and prod.
It can delete expired intermediates. Review the stored policy before enabling it.

```sh
.venv/bin/python -m orgmap.app.cli.cleanup --env test
```

Each new run records the selected lifetime. After successful assembly, the
default is seven days (ORGMAP_WORKSPACE_TTL_S). Failed and cancelled runs have
a 30-day recovery window (ORGMAP_RECOVERY_TTL_S). Successful partial runs
without an assembled snapshot require explicit follow-up. A sweep processes
at most 100 due runs per active organization. Disabled organizations are skipped.
The operation serializes with writers, checks for jobs and unexpired leases,
then removes the run's intermediate directory and PostgreSQL edge rows.
The lock file remains. PostgreSQL run metadata, checkpoints and final results
are retained. A retry can finish metadata cleanup after an interrupted deletion.
A new full analysis after expiry requires a new run ID.

## Cornucopia Console

The standalone Node process reads `UI_ENV`, `BACKEND_URL`, `UI_HOST` and
`UI_PORT` at startup. See the [test and production settings](phase12.md#serve-test-and-production-independently).
These settings are independent of the Python process.

## Research helpers and inference limits

Use the [Phase 8.1 configuration guide](phase8-1.md#configure-the-inference-server)
for the three model roles, serving tokenizer, context limits, concurrency and
helper policy. Export the settings into the processes. The new global slot
limit uses dedicated registry sessions on both legs. Budget additional connections
for waiting callers and preserve session affinity to PostgreSQL.
