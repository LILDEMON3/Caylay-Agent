CREATE TABLE IF NOT EXISTS persons (
    person_id VARCHAR PRIMARY KEY, kind VARCHAR, display_name VARCHAR, merged_into VARCHAR
);
CREATE TABLE IF NOT EXISTS account_person (
    account_id VARCHAR PRIMARY KEY, person_id VARCHAR
);
CREATE TABLE IF NOT EXISTS work_queue (
    item_id VARCHAR PRIMARY KEY DEFAULT uuid()::VARCHAR,
    person_id VARCHAR NOT NULL, question VARCHAR NOT NULL, status VARCHAR DEFAULT 'open',
    claimed_by VARCHAR, attempts INTEGER DEFAULT 0, priority INTEGER DEFAULT 0,
    round INTEGER DEFAULT 3, lease_until TIMESTAMPTZ, detail VARCHAR
);
CREATE TABLE IF NOT EXISTS verdicts (
    verdict_id VARCHAR PRIMARY KEY DEFAULT uuid()::VARCHAR,
    person_id VARCHAR, question VARCHAR, value VARCHAR, confidence VARCHAR,
    reasoning VARCHAR, evidence JSON, alternatives JSON, trace_id VARCHAR,
    created_at TIMESTAMPTZ DEFAULT current_timestamp, source VARCHAR DEFAULT 'agent',
    status VARCHAR DEFAULT 'accepted', checker_result VARCHAR, item_id VARCHAR
);
CREATE TABLE IF NOT EXISTS findings (
    finding_id VARCHAR PRIMARY KEY DEFAULT uuid()::VARCHAR,
    author VARCHAR, person_id VARCHAR, kind VARCHAR, body VARCHAR, verdict_id VARCHAR,
    created_at TIMESTAMPTZ DEFAULT current_timestamp, reply_to VARCHAR
);
CREATE TABLE IF NOT EXISTS entity_decisions (
    decision_id VARCHAR PRIMARY KEY DEFAULT uuid()::VARCHAR, subject VARCHAR,
    decision VARCHAR, target VARCHAR, evidence JSON, reasoning VARCHAR, author VARCHAR,
    created_at TIMESTAMPTZ DEFAULT current_timestamp
);
CREATE TABLE IF NOT EXISTS cluster_links (
    cluster_id VARCHAR PRIMARY KEY, person_id VARCHAR
);
CREATE TABLE IF NOT EXISTS mention_groups (
    mention_id VARCHAR PRIMARY KEY, cluster_id VARCHAR
);
CREATE TABLE IF NOT EXISTS research_state (
    name VARCHAR PRIMARY KEY, content JSON
);
-- A tool may interrupt after a different tool has already closed this item.
CREATE TABLE IF NOT EXISTS agent_interrupts (
    actor VARCHAR PRIMARY KEY, round INTEGER NOT NULL, item JSON NOT NULL, ticket VARCHAR
);
-- Stable per work item even when a replacement worker owns the next attempt.
CREATE TABLE IF NOT EXISTS investigations (
    investigation_id VARCHAR PRIMARY KEY, item_id VARCHAR NOT NULL,
    origin VARCHAR NOT NULL, parent_id VARCHAR, depth INTEGER NOT NULL,
    assignment JSON NOT NULL, status VARCHAR NOT NULL, attempts INTEGER DEFAULT 0,
    report JSON, updated_at TIMESTAMPTZ DEFAULT current_timestamp
);
