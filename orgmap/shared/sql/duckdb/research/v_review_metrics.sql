WITH records AS (
SELECT * FROM graph_metrics
)
SELECT * FROM records r
WHERE $term = '' OR contains(lower(to_json(r)::VARCHAR), lower($term))
ORDER BY revision,params_hash
LIMIT $page_size OFFSET $page_offset;
