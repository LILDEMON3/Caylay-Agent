WITH records AS (
SELECT * FROM conversations
)
SELECT * FROM records r
WHERE $term = '' OR contains(lower(to_json(r)::VARCHAR), lower($term))
ORDER BY started_at DESC,conversation_id
LIMIT $page_size OFFSET $page_offset;
