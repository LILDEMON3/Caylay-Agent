-- One schema per transaction. The runner verifies the search path before applying DDL.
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

-- The migration login retains ownership. The runtime can only read the revision.
GRANT USAGE ON SCHEMA {schema} TO {runtime_role};
GRANT SELECT ON alembic_version TO {runtime_role};
GRANT SELECT, INSERT, UPDATE ON runs, run_leases, cleanup_tasks TO {runtime_role};
GRANT SELECT, INSERT ON retention_policies TO {runtime_role};
GRANT SELECT, INSERT, UPDATE, DELETE ON jobs, run_checkpoints, graph_edges TO {runtime_role};
