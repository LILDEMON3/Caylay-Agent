WITH records AS (
SELECT * FROM mention_candidates
)
SELECT * FROM records r
WHERE $term = '' OR contains(lower(to_json(r)::VARCHAR), lower($term))
ORDER BY cluster_id
LIMIT $page_size OFFSET $page_offset;
