CREATE TABLE IF NOT EXISTS seed_sets (
    seed_set_id VARCHAR PRIMARY KEY, account_ids VARCHAR[] NOT NULL
);
CREATE TABLE IF NOT EXISTS seeds (
    account_id VARCHAR PRIMARY KEY, seed_set_id VARCHAR NOT NULL, origin VARCHAR NOT NULL,
    weight DOUBLE NOT NULL CHECK (weight > 0)
);
CREATE TABLE IF NOT EXISTS expansion_rounds (
    round INTEGER PRIMARY KEY, candidates JSON, accepted JSON, rejected JSON,
    drift_metric DOUBLE, boundary_score DOUBLE, stop_reason VARCHAR
);
CREATE TABLE IF NOT EXISTS conversation_meta (
    conversation_id VARCHAR PRIMARY KEY, starter VARCHAR, duration_s DOUBLE, n_segments BIGINT,
    hour_of_day INTEGER, weekday INTEGER, eligible BOOLEAN, pair_id VARCHAR, n_eligible BIGINT
);
CREATE TABLE IF NOT EXISTS extraction_queue (
    conversation_id VARCHAR PRIMARY KEY, pair_id VARCHAR, position BIGINT UNIQUE,
    batch_date DATE, rendered VARCHAR, tags JSON
);
CREATE TABLE IF NOT EXISTS pair_timelines (
    pair_id VARCHAR PRIMARY KEY, account_a VARCHAR, account_b VARCHAR,
    window_start TIMESTAMPTZ, window_end TIMESTAMPTZ,
    conversation_ids VARCHAR[], n_conversations BIGINT
);
