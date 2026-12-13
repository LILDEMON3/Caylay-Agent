WITH records AS (
SELECT m.*, g.cluster_id AS current_cluster, l.person_id, s.start_offset_s
FROM mentions m LEFT JOIN mention_groups g USING(mention_id)
LEFT JOIN cluster_links l ON g.cluster_id=l.cluster_id
LEFT JOIN transcript_segments s USING(msg_id)
)
SELECT * FROM records r
WHERE $term = '' OR contains(lower(to_json(r)::VARCHAR), lower($term))
ORDER BY started_at DESC,mention_id
LIMIT $page_size OFFSET $page_offset;
