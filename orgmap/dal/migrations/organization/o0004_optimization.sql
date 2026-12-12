CREATE TABLE optimization_runs (
    opt_id uuid PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES runs,
    record jsonb NOT NULL,
    calls integer NOT NULL DEFAULT 0,
    max_calls integer NOT NULL CHECK (max_calls>0),
    seconds integer NOT NULL CHECK (seconds>0),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    started_at timestamptz,
    CHECK (calls BETWEEN 0 AND max_calls)
);
GRANT SELECT, INSERT ON optimization_runs TO {runtime_role};
GRANT UPDATE (record,calls,started_at) ON optimization_runs TO {runtime_role};
