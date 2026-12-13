INSERT INTO retention_policies (run_id, category, ttl_seconds)
VALUES (:run_id, 'workspace', :normal), (:run_id, 'recovery', :recovery)
ON CONFLICT DO NOTHING
