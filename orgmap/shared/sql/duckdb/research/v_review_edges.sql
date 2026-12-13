WITH records AS (
SELECT * FROM graph_layers
)
SELECT * FROM records r
WHERE $term = '' OR contains(lower(to_json(r)::VARCHAR), lower($term))
ORDER BY period,layer,src,dst
LIMIT $page_size OFFSET $page_offset;
