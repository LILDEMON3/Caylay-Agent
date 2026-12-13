WITH renewed AS (
    UPDATE jobs
    SET heartbeat_at = statement_timestamp(),
        lease_expires_at = statement_timestamp() + CAST(:ttl AS interval),
        updated_at = statement_timestamp()
    WHERE job_id = :job_id AND run_id = :run_id AND lease_token = :token
      AND status = 'running' AND lease_expires_at > clock_timestamp()
    RETURNING run_id, heartbeat_at, lease_expires_at
)
UPDATE run_leases l
SET heartbeat_at = renewed.heartbeat_at, expires_at = renewed.lease_expires_at
FROM renewed
WHERE l.run_id = renewed.run_id AND l.owner_id = CAST(:token AS text)
  AND l.expires_at > clock_timestamp()
RETURNING l.run_id
