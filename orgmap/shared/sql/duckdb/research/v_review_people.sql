WITH records AS (
SELECT p.*, (SELECT list(account_id ORDER BY account_id) FROM account_person a
 WHERE a.person_id=p.person_id) AS accounts FROM persons p
)
SELECT * FROM records r
WHERE $term = '' OR contains(lower(to_json(r)::VARCHAR), lower($term))
ORDER BY person_id
LIMIT $page_size OFFSET $page_offset;
