WITH records AS (
SELECT * FROM segment_acts
)
SELECT * FROM records r
WHERE $term = '' OR contains(lower(to_json(r)::VARCHAR), lower($term))
ORDER BY conversation_id,msg_id
LIMIT $page_size OFFSET $page_offset;
