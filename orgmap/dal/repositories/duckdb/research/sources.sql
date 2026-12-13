SELECT c.claim_id, c.type, c.subject, c.object, e.msg_id, e.quote
FROM claims c JOIN evidence e USING(claim_id)
WHERE c.status='verified' AND c.claim_id IN (SELECT unnest($claims::VARCHAR[]))
UNION ALL
SELECT NULL,NULL,s.speaker_account,NULL,s.msg_id,s.text
FROM transcript_segments s WHERE s.msg_id IN (SELECT unnest($messages::VARCHAR[]));
