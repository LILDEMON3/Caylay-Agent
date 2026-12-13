CREATE TABLE versions (
    version_id uuid PRIMARY KEY,
    kind text NOT NULL CHECK (kind IN ('prompt','skill','config','catalog')),
    name text NOT NULL,
    body text NOT NULL,
    purpose text NOT NULL,
    parent_id uuid,
    base_id uuid,
    diff text NOT NULL,
    status text NOT NULL CHECK (status IN ('draft','test','prod','retired')),
    active boolean NOT NULL DEFAULT false,
    created_by text NOT NULL CHECK (created_by IN ('human','gepa','builtin','library')),
    metrics jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE UNIQUE INDEX current_version ON versions(kind,name) WHERE active;
CREATE TABLE version_events (
    event_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    version_id uuid NOT NULL REFERENCES versions,
    prior_id uuid REFERENCES versions,
    action text NOT NULL,
    actor text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE ratings (
    rating_id uuid PRIMARY KEY,
    run_id uuid NOT NULL,
    snapshot_id uuid NOT NULL,
    target_type text NOT NULL,
    target_id text NOT NULL,
    label text NOT NULL,
    comment text NOT NULL,
    rater text NOT NULL,
    facts jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (run_id,snapshot_id) REFERENCES tree_snapshots (run_id,snapshot_id)
);
CREATE INDEX rating_targets ON ratings(run_id,snapshot_id,target_type,target_id,rater,created_at);
GRANT SELECT, INSERT ON ratings, versions, version_events TO {runtime_role};
GRANT UPDATE (status, active) ON versions TO {runtime_role};
