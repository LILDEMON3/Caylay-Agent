SELECT t.run_id, t.category
FROM cleanup_tasks t JOIN runs r USING (run_id)
JOIN retention_policies p USING (run_id, category)
WHERE t.completed_at IS NULL AND t.due_at <= statement_timestamp()
  AND t.due_at = r.finished_at + p.ttl_seconds * interval '1 second'
  AND ((r.status = 'completed' AND t.category = 'workspace')
    OR (r.status IN ('failed','cancelled') AND t.category = 'recovery'))
ORDER BY t.due_at LIMIT :batch
