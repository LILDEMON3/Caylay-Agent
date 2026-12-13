# Step 0.6 · PostgreSQL schema

This reference describes the original foundation tables. Use the
[deployment guide](DEPLOYMENT.md) for current heads, complete table creation,
agent storage, moving data and psql inspection. Alembic owns the DDL.

## 1. Registry database

One database address per organization, with distinct runtime logins for test
and prod. Use a canonical hostname. Database credentials come from the
deployment environment. The gateway controls HTTP access.
The registry stores routing information for active organizations.

```sql
CREATE TABLE public.organizations (
    organization_id text PRIMARY KEY CHECK (organization_id ~ '[^[:space:]]'),
    name text NOT NULL CHECK (btrim(name) <> ''),
    db_host text NOT NULL CHECK (btrim(db_host) <> ''),
    db_port integer NOT NULL CHECK (db_port BETWEEN 1 AND 65535),
    db_name text NOT NULL CHECK (btrim(db_name) <> ''),
    test_user text NOT NULL CHECK (btrim(test_user) <> ''),
    prod_user text NOT NULL CHECK (btrim(prod_user) <> ''),
    status text NOT NULL DEFAULT 'disabled' CHECK (status IN ('disabled', 'active')),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (test_user <> prod_user)
);

CREATE UNIQUE INDEX organizations_endpoint
    ON public.organizations (lower(db_host), db_port, db_name);
```

The runtime login inherits SELECT on public.organizations and public.alembic_version
through orgmap_registry_reader. An operator
enables a route after the organization schemas and grants are ready. Consumers
must check organization status, environment, expiration and revocation.

## 2. Organization databases

Grant CONNECT on the intended database to the migrator and the two distinct
runtime logins. Restrict public and inherited access. Create both schemas
under the migration role. Reuse existing schemas only after verifying ownership.

```sql
CREATE SCHEMA IF NOT EXISTS test;
CREATE SCHEMA IF NOT EXISTS prod;
REVOKE ALL ON SCHEMA test, prod FROM PUBLIC;
```

Apply the remaining definitions independently in each schema with a transaction-local
search path and an explicitly selected Alembic version schema. For instance, use
`SET LOCAL search_path TO test, pg_temp` for test. The schema identifies the
environment. Repeating it in each run row would allow contradictory values.
Use one Alembic revision history for the registry and a second shared by both
organization schemas. Alembic manages its own version table in each target.

### Runtime grants

Revision `o0001_run_storage` selects the registered test_user or prod_user.
It grants USAGE on its own schema and these table privileges.

| Tables | Privileges |
|---|---|
| alembic_version | SELECT |
| retention_policies | SELECT, INSERT |
| runs, run_leases, cleanup_tasks | SELECT, INSERT, UPDATE |
| jobs, run_checkpoints, graph_edges | SELECT, INSERT, UPDATE, DELETE |

Before commit the runner checks effective CONNECT, USAGE on the target,
no CREATE on either schema and no USAGE on the other schema. Administrators
must also prevent role switching into more privileged roles and restrict access
to other organization databases.

### Run lifetime and recovery

```sql
CREATE TABLE runs (
    run_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    status text NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued', 'running', 'paused', 'completed', 'failed', 'cancelled')),
    versions jsonb NOT NULL CHECK (jsonb_typeof(versions) = 'object'),
    params jsonb NOT NULL CHECK (jsonb_typeof(params) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    CHECK ((status IN ('completed', 'failed', 'cancelled')) = (finished_at IS NOT NULL)),
    CHECK (finished_at >= created_at)
);

CREATE TABLE run_leases (
    run_id uuid PRIMARY KEY REFERENCES runs,
    owner_id text NOT NULL,
    generation bigint NOT NULL CHECK (generation > 0),
    heartbeat_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL CHECK (expires_at > heartbeat_at)
);

CREATE TABLE run_checkpoints (
    run_id uuid NOT NULL REFERENCES runs,
    stage text NOT NULL,
    work_key text NOT NULL,
    generation bigint NOT NULL CHECK (generation > 0),
    progress jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, stage, work_key)
);
```

A run lease coordinates one writer for derived files. Job leases below permit
parallel work within the run. A takeover increments the generation. The write
transaction must verify the current generation and lease expiry. A database
lease alone cannot fence writes to a shared file. The storage owner also needs
exclusive volume access or generation-specific files. Checkpoints hold small
references to recoverable output. Seed set references arrive with ingestion.

### Background work

```sql
CREATE TABLE jobs (
    job_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id uuid NOT NULL REFERENCES runs,
    kind text NOT NULL,
    work_key text NOT NULL,
    payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
    status text NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued', 'running', 'retry_wait', 'succeeded', 'failed', 'cancelled')),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    max_attempts integer NOT NULL CHECK (max_attempts > 0),
    run_after timestamptz NOT NULL DEFAULT now(),
    locked_by text,
    lease_token uuid,
    heartbeat_at timestamptz,
    lease_expires_at timestamptz,
    trace_id text,
    error_code text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    UNIQUE (run_id, kind, work_key),
    CHECK (attempts <= max_attempts),
    CHECK ((status IN ('succeeded', 'failed', 'cancelled')) = (finished_at IS NOT NULL)),
    CHECK (CASE WHEN status = 'running' THEN
        locked_by IS NOT NULL AND lease_token IS NOT NULL
        AND heartbeat_at IS NOT NULL AND lease_expires_at IS NOT NULL
        AND lease_expires_at > heartbeat_at
    ELSE
        locked_by IS NULL AND lease_token IS NULL
        AND heartbeat_at IS NULL AND lease_expires_at IS NULL
    END)
);

CREATE INDEX jobs_due ON jobs (run_after, job_id)
    WHERE status IN ('queued', 'retry_wait');
CREATE INDEX jobs_expired ON jobs (lease_expires_at, job_id)
    WHERE status = 'running';
```

The unique work key makes repeated enqueue requests safe while the row exists.
A claim must exclude paused or terminal runs and exhausted jobs. Reclaiming work
requires a fresh token. Renewal, completion and failure must all check the token
and expiry atomically. Workers implement these operations in a later step.

### Derived edges and retention

```sql
CREATE TABLE graph_edges (
    run_id uuid NOT NULL REFERENCES runs,
    layer text NOT NULL,
    params_hash text NOT NULL,
    src text NOT NULL,
    dst text NOT NULL,
    weight double precision NOT NULL,
    n bigint NOT NULL CHECK (n >= 0),
    minutes double precision NOT NULL CHECK (minutes >= 0),
    PRIMARY KEY (run_id, layer, params_hash, src, dst)
);

CREATE TABLE retention_policies (
    run_id uuid NOT NULL REFERENCES runs,
    category text NOT NULL,
    ttl_seconds bigint NOT NULL CHECK (ttl_seconds > 0),
    PRIMARY KEY (run_id, category)
);

CREATE TABLE cleanup_tasks (
    run_id uuid NOT NULL,
    category text NOT NULL,
    due_at timestamptz NOT NULL,
    completed_at timestamptz,
    PRIMARY KEY (run_id, category),
    FOREIGN KEY (run_id, category) REFERENCES retention_policies
);

CREATE INDEX cleanup_due ON cleanup_tasks (due_at) WHERE completed_at IS NULL;
```

PostgreSQL edges are used only when selected. DuckDB remains the default edge
backend. A policy snapshots a temporary category's lifetime for one run. Schedule
cleanup after terminal status, with a separate recovery window for failures.
Recheck status and output durability before deleting anything. Cleanup jobs use
the regular queue for retries and leases. Final results, their supporting quotes
and required version references remain outside TTL cleanup. No TTL durations
or deletion jobs are enabled by this migration.

## Migration review sequence

1. Review the registry revision and its read-only runtime grants.
2. Review the organization revision and schema-specific runtime grants. Each
   role needs CONNECT on its own database, USAGE on its own schema and only
   necessary table operations. Revoke inherited access to the other schema.
3. Use the migration role outside API and worker startup. Serialize upgrades
   per database and verify both schema versions before enabling a route.
4. Confirm role isolation and recovery on manually supplied organization
   databases. Do not seed records or create organizations automatically.

## Phase 8.1 · Delegated work

The per-run DuckDB table `investigations` stores one assignment per stable
`investigation_id`. Fields include `item_id`, originating role, parent ID,
depth, JSON assignment, status, attempt count, optional JSON report and update time.
Statuses are pending, running, complete and failed. The workspace TTL removes it.
PostgreSQL uses existing LangGraph checkpoints and session advisory locks in the
registry. There is no new durable transcript table or Alembic revision.
