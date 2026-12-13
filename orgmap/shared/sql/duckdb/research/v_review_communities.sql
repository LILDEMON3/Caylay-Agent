WITH records AS (
SELECT * FROM graph_communities
)
SELECT * FROM records r
WHERE $term = '' OR contains(lower(to_json(r)::VARCHAR), lower($term))
ORDER BY community,account_id
LIMIT $page_size OFFSET $page_offset;
