CREATE TABLE IF NOT EXISTS extractor_configs (
    prompt_version VARCHAR PRIMARY KEY, output_schema JSON
);
CREATE TABLE IF NOT EXISTS extracted (
    conversation_id VARCHAR PRIMARY KEY, prompt_version VARCHAR, rendered_hash VARCHAR,
    trace_id VARCHAR
);
CREATE TABLE IF NOT EXISTS segment_acts (
    msg_id VARCHAR PRIMARY KEY, run_id VARCHAR, conversation_id VARCHAR, act VARCHAR,
    addressee VARCHAR, confidence DOUBLE, first_label VARCHAR, proposal VARCHAR
);
CREATE TABLE IF NOT EXISTS claims_raw (
    claim_id VARCHAR PRIMARY KEY, run_id VARCHAR, extractor_id VARCHAR, prompt_version VARCHAR,
    source VARCHAR, pair_id VARCHAR, conversation_id VARCHAR, section VARCHAR, type VARCHAR,
    subject VARCHAR, object VARCHAR, value VARCHAR, strength VARCHAR, evidence JSON,
    note VARCHAR, hints JSON, proposal VARCHAR
);
CREATE OR REPLACE VIEW catalog_proposals AS
    SELECT conversation_id, type AS kind, proposal FROM claims_raw
    WHERE value = 'other' AND proposal IS NOT NULL
    UNION ALL
    SELECT conversation_id, 'dialogue_act', proposal FROM segment_acts
    WHERE act = 'other' AND proposal IS NOT NULL;
