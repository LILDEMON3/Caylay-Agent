-- Single-stage success must not age out intermediate data before assembly.
WITH eligible AS (
    SELECT r.run_id, r.finished_at,
           CASE WHEN r.status = 'completed' THEN 'workspace' ELSE 'recovery' END AS category
    FROM runs r
    WHERE r.status IN ('failed', 'cancelled') OR
    (r.status = 'completed' AND EXISTS (
        SELECT FROM run_checkpoints c WHERE c.run_id = r.run_id
        AND c.stage = 'assemble' AND c.progress ->> 'status' = 'succeeded'
    ))
)
INSERT INTO cleanup_tasks (run_id, category, due_at)
SELECT e.run_id, e.category, e.finished_at + p.ttl_seconds * interval '1 second'
FROM eligible e JOIN retention_policies p USING (run_id, category)
ON CONFLICT (run_id, category) DO UPDATE
SET due_at = excluded.due_at
WHERE cleanup_tasks.completed_at IS NULL AND cleanup_tasks.due_at <> excluded.due_at
