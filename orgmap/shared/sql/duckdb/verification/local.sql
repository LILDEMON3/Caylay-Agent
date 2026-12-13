SELECT msg_id, text, speaker_account, conversation_id
FROM transcript_segments WHERE conversation_id = ? ORDER BY segment_index
