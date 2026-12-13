SELECT * FROM findings WHERE ($person IS NULL OR person_id=$person)
AND ($kind IS NULL OR kind=$kind) ORDER BY created_at DESC,finding_id LIMIT 50 OFFSET $offset;
