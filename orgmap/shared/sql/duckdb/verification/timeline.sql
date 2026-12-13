SELECT s.msg_id, s.text, s.speaker_account, s.conversation_id
FROM transcript_segments s
JOIN conversation_meta m USING (conversation_id)
JOIN conversations c USING (conversation_id)
WHERE m.pair_id = (SELECT pair_id FROM conversation_meta WHERE conversation_id = ?)
ORDER BY c.started_at, c.conversation_id, s.segment_index
