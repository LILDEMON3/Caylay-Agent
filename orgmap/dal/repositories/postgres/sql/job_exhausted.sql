-- A crash on the final attempt cannot leave the job running indefinitely.
WITH expired AS (
    SELECT j.job_id
    FROM jobs j JOIN runs r USING (run_id)
    WHERE j.status = 'running' AND j.attempts >= j.max_attempts
      AND j.lease_expires_at <= statement_timestamp()
      AND r.status IN ('running', 'queued')
    ORDER BY j.lease_expires_at, j.job_id
    LIMIT 1 FOR UPDATE OF j, r SKIP LOCKED
)
UPDATE jobs j
SET status = 'failed', error_code = 'LeaseExpired', finished_at = clock_timestamp(),
    updated_at = clock_timestamp(), locked_by = NULL, lease_token = NULL,
    heartbeat_at = NULL, lease_expires_at = NULL
FROM expired WHERE j.job_id = expired.job_id
RETURNING j.run_id
