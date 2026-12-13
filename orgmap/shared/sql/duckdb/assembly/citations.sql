-- Extract only the intervals actually used by accepted verdicts, before workspace expiry.
WITH accepted AS (
    SELECT verdict_id, evidence FROM verdicts WHERE status='accepted'
    UNION ALL
    SELECT decision_id, evidence FROM entity_decisions
    WHERE decision IN ('link_to_account','new_shadow_person')
), cited AS (
    SELECT v.verdict_id, CAST(j.key AS INTEGER) AS position,
        j.value->>'msg_id' AS msg_id,
        CAST(j.value->>'start_char' AS INTEGER) AS first_char,
        CAST(j.value->>'end_char' AS INTEGER) AS last_char
    FROM accepted v, json_each(v.evidence) j
)
SELECT cited.verdict_id, cited.position, s.conversation_id, c.started_at, s.start_offset_s,
       s.speaker_account, substr(s.text, first_char + 1, last_char - first_char) AS source_text
FROM cited JOIN transcript_segments s USING (msg_id)
JOIN conversations c USING (conversation_id);
