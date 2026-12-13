-- Follow only the eligible message IDs selected by preparation. Bound each large turn too.
SELECT s.segment_index, s.msg_id, s.speaker_account, length(s.text) AS total,
       substr(s.text, 1 + IF(s.segment_index=$segment,$skip,0), $chars) AS fragment
FROM transcript_segments s JOIN extraction_queue q USING (conversation_id)
WHERE s.conversation_id=$conversation AND s.segment_index >= $segment
  AND json_extract_string(q.tags, '$.m' || (s.segment_index + 1)::VARCHAR) = s.msg_id
ORDER BY s.segment_index LIMIT $rows;
