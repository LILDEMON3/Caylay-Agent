SELECT msg_id,text,speaker_account FROM transcript_segments
WHERE conversation_id=(SELECT conversation_id FROM transcript_segments WHERE msg_id=$msg)
ORDER BY segment_index;
