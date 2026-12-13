-- Attribute the mention to the speaker of the aligned source segment, even after relocation.
CREATE OR REPLACE TABLE mentions AS
SELECT m.*, e.msg_id, c.value AS surface_text, c.hints, c.note,
       s.speaker_account AS mentioner, s.conversation_id, session.started_at,
       CASE c.hints->>'addressee' WHEN 'a' THEN session.account_a
            WHEN 'b' THEN session.account_b ELSE 'all' END AS addressee,
       e.quote, e.match
FROM cluster_map m JOIN claims c ON m.mention_id = c.claim_id
JOIN evidence e ON e.claim_id = c.claim_id
JOIN transcript_segments s ON s.msg_id = e.msg_id
JOIN conversations session ON session.conversation_id = s.conversation_id
QUALIFY row_number() OVER (
    PARTITION BY m.mention_id
    ORDER BY contains(lower(e.quote), lower(c.value)) DESC, e.score DESC, e.evidence_id
) = 1;
