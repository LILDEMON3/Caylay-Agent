CREATE OR REPLACE TABLE next_grades (
    claim_id VARCHAR PRIMARY KEY, grade VARCHAR, strength VARCHAR, checker_result VARCHAR,
    reject_reason VARCHAR
);
CREATE OR REPLACE TABLE next_evidence (
    evidence_id VARCHAR PRIMARY KEY, claim_id VARCHAR, msg_id VARCHAR,
    start_char BIGINT, end_char BIGINT, quote VARCHAR, match VARCHAR, score DOUBLE
);
