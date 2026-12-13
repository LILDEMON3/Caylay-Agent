-- One occurrence per verified mention claim, using the representative span
-- selected by entity extraction. Current groups reflect research splits and merges.
SELECT m.mention_id, coalesce(g.cluster_id, m.cluster_id) AS current_group,
       l.person_id, m.surface_text, m.msg_id, m.quote, e.evidence_id,
       e.start_char, e.end_char, e.match, e.score, s.conversation_id,
       c.started_at AS conversation_start, s.start_offset_s, s.speaker_account,
       substr(s.text, e.start_char + 1, e.end_char - e.start_char) AS source_text
FROM mentions m
JOIN claims v ON v.claim_id=m.mention_id AND v.status='verified'
LEFT JOIN mention_groups g ON g.mention_id=m.mention_id
LEFT JOIN cluster_links l ON l.cluster_id=coalesce(g.cluster_id, m.cluster_id)
LEFT JOIN evidence e ON e.claim_id=m.mention_id AND e.msg_id=m.msg_id AND e.quote=m.quote
LEFT JOIN transcript_segments s ON s.msg_id=m.msg_id AND s.conversation_id=m.conversation_id
LEFT JOIN conversations c ON c.conversation_id=s.conversation_id
QUALIFY row_number() OVER (PARTITION BY m.mention_id ORDER BY e.score DESC, e.evidence_id)=1
ORDER BY current_group, c.started_at, s.segment_index, m.mention_id;
