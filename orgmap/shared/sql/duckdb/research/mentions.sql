SELECT * FROM v_mentions_of WHERE person_id=$person OR cluster_id=$cluster
ORDER BY started_at,mention_id LIMIT $cap OFFSET $offset;
