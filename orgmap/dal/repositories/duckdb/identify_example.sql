SELECT conversation_id,account_a,account_b FROM transcript_segments JOIN conversations USING(conversation_id)
WHERE msg_id=?
