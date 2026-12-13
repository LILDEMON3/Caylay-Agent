WITH records AS (
SELECT * FROM work_queue
)
SELECT * FROM records r
WHERE $term = '' OR contains(lower(to_json(r)::VARCHAR), lower($term))
ORDER BY round, priority DESC, item_id
LIMIT $page_size OFFSET $page_offset;
