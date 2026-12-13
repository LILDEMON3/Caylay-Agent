CREATE TABLE IF NOT EXISTS sources (
    source_id VARCHAR PRIMARY KEY, kind VARCHAR UNIQUE NOT NULL,
    config JSON NOT NULL, enabled BOOLEAN DEFAULT true
);
CREATE TABLE IF NOT EXISTS sync_state (
    source_id VARCHAR, scope VARCHAR, cursor VARCHAR, last_success_at TIMESTAMPTZ,
    error VARCHAR, done BOOLEAN DEFAULT false, watermark VARCHAR, query_key VARCHAR,
    PRIMARY KEY (source_id, scope)
);
CREATE TABLE IF NOT EXISTS raw_payloads (
    payload_id UUID PRIMARY KEY DEFAULT uuid(), source_id VARCHAR NOT NULL,
    fetched_at TIMESTAMPTZ DEFAULT now(), request_meta JSON NOT NULL, body VARCHAR NOT NULL
);
CREATE TABLE IF NOT EXISTS query_batches (
    batch_id VARCHAR PRIMARY KEY, round INTEGER, account_ids VARCHAR[], requested_at TIMESTAMPTZ DEFAULT now(),
    status VARCHAR DEFAULT 'running', n_rows BIGINT DEFAULT 0
);
CREATE TABLE IF NOT EXISTS accounts (
    account_id VARCHAR PRIMARY KEY, handle VARCHAR, display_name VARCHAR, profile JSON,
    is_bot BOOLEAN, observation VARCHAR DEFAULT 'partial', first_queried_batch VARCHAR
);
CREATE TABLE IF NOT EXISTS endpoints (
    endpoint_id VARCHAR PRIMARY KEY, n_accounts BIGINT, is_shared BOOLEAN, notes VARCHAR
);
CREATE TABLE IF NOT EXISTS endpoint_usage (
    account_id VARCHAR, endpoint_id VARCHAR, first_seen TIMESTAMPTZ,
    last_seen TIMESTAMPTZ, n_conversations BIGINT, PRIMARY KEY(account_id, endpoint_id)
);
CREATE TABLE IF NOT EXISTS conversations (
    conversation_id VARCHAR PRIMARY KEY, account_a VARCHAR NOT NULL, account_b VARCHAR NOT NULL,
    endpoint_a VARCHAR, endpoint_b VARCHAR, starter_account VARCHAR,
    started_at TIMESTAMPTZ NOT NULL, ended_at TIMESTAMPTZ NOT NULL, duration_s DOUBLE NOT NULL,
    transcript_status VARCHAR DEFAULT 'pending'
);
CREATE TABLE IF NOT EXISTS conversation_observations (
    conversation_id VARCHAR, queried_account VARCHAR, batch_id VARCHAR,
    raw_direction VARCHAR, fetched_at TIMESTAMPTZ DEFAULT now(), direction_conflict BOOLEAN,
    PRIMARY KEY (conversation_id, queried_account, batch_id, raw_direction)
);
CREATE TABLE IF NOT EXISTS transcript_segments (
    msg_id VARCHAR PRIMARY KEY, conversation_id VARCHAR, segment_index INTEGER,
    speaker_side VARCHAR, speaker_account VARCHAR, start_offset_s DOUBLE, text VARCHAR,
    UNIQUE(conversation_id, segment_index)
);
CREATE TABLE IF NOT EXISTS transcript_jobs (
    sync_key VARCHAR, conversation_id VARCHAR, done BOOLEAN DEFAULT false,
    PRIMARY KEY(sync_key, conversation_id)
);
CREATE TABLE IF NOT EXISTS seen_cursors (
    batch_id VARCHAR, cursor_hash VARCHAR, PRIMARY KEY(batch_id, cursor_hash)
);
