WITH records AS (
SELECT * FROM findings
)
SELECT * FROM records r
WHERE $term = '' OR contains(lower(to_json(r)::VARCHAR), lower($term))
ORDER BY created_at DESC, finding_id
LIMIT $page_size OFFSET $page_offset;
