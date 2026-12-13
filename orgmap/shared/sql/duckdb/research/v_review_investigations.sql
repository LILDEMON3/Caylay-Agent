WITH records AS (
SELECT i.*, w.person_id,w.question FROM investigations i
LEFT JOIN work_queue w USING (item_id)
)
SELECT * FROM records r
WHERE $term = '' OR contains(lower(to_json(r)::VARCHAR), lower($term))
ORDER BY updated_at DESC, investigation_id
LIMIT $page_size OFFSET $page_offset;
