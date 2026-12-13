WITH records AS (
SELECT c.*, r.evidence AS proposed_evidence,
       (SELECT list(struct_pack(msg_id:=e.msg_id, quote:=e.quote, match:=e.match,
                                score:=e.score, start_char:=e.start_char, end_char:=e.end_char,
                                speaker_account:=s.speaker_account, conversation_id:=s.conversation_id,
                                conversation_start:=v.started_at, start_offset_s:=s.start_offset_s)
                    ORDER BY e.evidence_id)
        FROM evidence e LEFT JOIN transcript_segments s ON e.msg_id=s.msg_id
        LEFT JOIN conversations v ON v.conversation_id=s.conversation_id
        WHERE e.claim_id=c.claim_id) AS evidence
FROM claims c LEFT JOIN claims_raw r USING(claim_id)
)
SELECT * FROM records r
WHERE $term = '' OR contains(lower(to_json(r)::VARCHAR), lower($term))
ORDER BY claim_id
LIMIT $page_size OFFSET $page_offset;
