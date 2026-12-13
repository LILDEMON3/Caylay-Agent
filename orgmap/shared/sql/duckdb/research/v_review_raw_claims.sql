WITH records AS (
SELECT * FROM claims_raw
)
SELECT * FROM records r
WHERE $term = '' OR contains(lower(to_json(r)::VARCHAR), lower($term))
ORDER BY claim_id
LIMIT $page_size OFFSET $page_offset;
