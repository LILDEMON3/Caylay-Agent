-- The caller holds the run row lock, serializing concurrent submissions.
INSERT INTO jobs (run_id, kind, work_key, payload, max_attempts)
SELECT :run_id, :kind, :work_key, CAST(:payload AS jsonb), :max_attempts
WHERE NOT EXISTS (
    SELECT FROM jobs WHERE run_id = :run_id AND status IN ('queued', 'retry_wait', 'running')
)
RETURNING job_id
