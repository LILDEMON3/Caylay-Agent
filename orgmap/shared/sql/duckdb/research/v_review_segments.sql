WITH records AS (
SELECT s.*,c.started_at AS conversation_start FROM transcript_segments s
JOIN conversations c USING (conversation_id)
)
SELECT * FROM records r
WHERE $term = '' OR contains(lower(to_json(r)::VARCHAR), lower($term))
ORDER BY conversation_start DESC,conversation_id,segment_index
LIMIT $page_size OFFSET $page_offset;
