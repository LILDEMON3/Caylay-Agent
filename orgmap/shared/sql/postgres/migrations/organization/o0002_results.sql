CREATE TABLE tree_snapshots (
    snapshot_id uuid PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES runs,
    ordinal bigint GENERATED ALWAYS AS IDENTITY,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    inputs jsonb NOT NULL,
    tree jsonb NOT NULL,
    cards jsonb NOT NULL,
    flags jsonb NOT NULL,
    method_params jsonb NOT NULL,
    UNIQUE (run_id, ordinal),
    UNIQUE (run_id, snapshot_id)
);
GRANT SELECT, INSERT ON tree_snapshots TO {runtime_role};
