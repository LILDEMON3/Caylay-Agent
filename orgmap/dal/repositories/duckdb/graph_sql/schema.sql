CREATE TABLE IF NOT EXISTS graph_act_weights (
    version VARCHAR PRIMARY KEY,
    weights JSON NOT NULL
);
CREATE TABLE IF NOT EXISTS graph_metrics (
    revision VARCHAR NOT NULL,
    params_hash VARCHAR NOT NULL,
    tool VARCHAR NOT NULL,
    layer VARCHAR NOT NULL,
    result JSON NOT NULL,
    PRIMARY KEY (revision, params_hash)
);
DELETE FROM graph_metrics;
CREATE OR REPLACE TABLE graph_communities (
    account_id VARCHAR PRIMARY KEY,
    community INTEGER NOT NULL
);
CREATE OR REPLACE TABLE graph_layers (
    period VARCHAR, layer VARCHAR, src VARCHAR, dst VARCHAR,
    weight DOUBLE, n BIGINT, minutes DOUBLE
);
-- Build both UTC month and all-time aggregates from the same session rows.
CREATE OR REPLACE TEMP VIEW graph_sessions AS
SELECT conversation_id, account_a, account_b, starter_account, endpoint_a, endpoint_b,
       started_at AT TIME ZONE 'UTC' AS start_utc,
       strftime(started_at AT TIME ZONE 'UTC', '%Y-%m') AS period,
       coalesce(duration_s, 0) AS seconds
FROM conversations WHERE account_a <> account_b;
CREATE OR REPLACE TABLE graph_exports (
    scope_key VARCHAR PRIMARY KEY, edge_hash VARCHAR NOT NULL
);
