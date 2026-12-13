SELECT s.* FROM transcript_segments s JOIN transcript_segments target USING(conversation_id)
WHERE target.msg_id = $msg_id AND abs(s.segment_index - target.segment_index) <= $radius
ORDER BY s.segment_index;
