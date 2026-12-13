WITH records AS (
SELECT * FROM agent_tool_calls
)
SELECT * FROM records r
WHERE $term = '' OR contains(lower(to_json(r)::VARCHAR), lower($term))
ORDER BY created_at DESC,call_id
LIMIT $page_size OFFSET $page_offset;
