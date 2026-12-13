SELECT true
FROM cleanup_tasks t JOIN runs r USING (run_id)
JOIN retention_policies p USING (run_id, category)
WHERE t.run_id = :run_id AND t.category = :category AND t.completed_at IS NULL
  AND t.due_at <= statement_timestamp()
  AND t.due_at = r.finished_at + p.ttl_seconds * interval '1 second'
  AND ((r.status = 'completed' AND t.category = 'workspace')
    OR (r.status IN ('failed','cancelled') AND t.category = 'recovery'))
  AND NOT EXISTS (SELECT FROM jobs j WHERE j.run_id = r.run_id
                  AND j.status IN ('queued','running','retry_wait'))
  AND NOT EXISTS (SELECT FROM run_leases l WHERE l.run_id = r.run_id
                  AND l.expires_at > clock_timestamp())
FOR UPDATE OF r,t SKIP LOCKED
