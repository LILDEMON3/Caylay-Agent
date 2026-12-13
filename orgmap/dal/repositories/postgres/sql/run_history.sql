SELECT run_id, status, created_at, finished_at,
       coalesce(jsonb_array_length(params -> 'seeds'), 0) AS seed_count
FROM runs
WHERE (CAST(:cursor AS uuid) IS NULL OR (created_at, run_id) < (
    SELECT created_at, run_id FROM runs WHERE run_id = :cursor
))
AND (CAST(:status AS text) IS NULL OR status = :status)
AND CAST(run_id AS text) LIKE lower(:prefix) || '%'
ORDER BY created_at DESC, run_id DESC
LIMIT :row_limit
