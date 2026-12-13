WITH finished AS (
    UPDATE jobs
    SET status = :status, error_code = :error_code,
        run_after = CASE WHEN :status = 'retry_wait'
            THEN clock_timestamp() + CAST(:delay AS interval) ELSE run_after END,
        finished_at = CASE WHEN :status <> 'retry_wait' THEN clock_timestamp() END,
        updated_at = clock_timestamp(), lease_token = NULL, locked_by = NULL,
        lease_expires_at = NULL, heartbeat_at = NULL
    WHERE job_id = :job_id AND run_id = :run_id AND lease_token = :token
      AND status = 'running' AND lease_expires_at > clock_timestamp()
      AND (:status <> 'retry_wait' OR attempts < max_attempts)
    RETURNING run_id
)
UPDATE run_leases l
SET expires_at = GREATEST(clock_timestamp(), l.heartbeat_at + interval '1 microsecond')
FROM finished
WHERE l.run_id = finished.run_id AND l.owner_id = CAST(:token AS text)
  AND l.expires_at > clock_timestamp()
RETURNING l.run_id
