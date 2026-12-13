CREATE OR REPLACE TABLE claims AS
SELECT r.claim_id, r.claim_id AS raw_claim_id, r.run_id, r.extractor_id,
    r.prompt_version, r.source, r.pair_id, r.conversation_id, r.section, r.type,
    r.subject, r.object, r.value, r.note, r.hints, r.proposal,
    g.grade, g.strength, g.checker_result, g.reject_reason,
    CASE WHEN g.reject_reason IS NULL THEN 'verified' ELSE 'rejected' END AS status
FROM claims_raw r JOIN next_grades g USING (claim_id);
CREATE OR REPLACE TABLE evidence AS SELECT * FROM next_evidence;
DROP TABLE next_grades;
DROP TABLE next_evidence;
