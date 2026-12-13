WITH candidate AS (
    SELECT j.job_id, j.run_id
    FROM jobs j JOIN runs r USING (run_id)
    WHERE r.status IN ('queued', 'running')
      AND j.attempts < j.max_attempts
      AND (
        (j.status IN ('queued', 'retry_wait') AND j.run_after <= statement_timestamp())
        OR (j.status = 'running' AND j.lease_expires_at <= statement_timestamp())
      )
      AND NOT EXISTS (
          SELECT FROM run_leases l WHERE l.run_id = j.run_id
              AND l.expires_at > statement_timestamp()
      )
    ORDER BY j.run_after, j.job_id
    LIMIT 1 FOR UPDATE OF j, r SKIP LOCKED
), owner AS (
    INSERT INTO run_leases (run_id, owner_id, generation, heartbeat_at, expires_at)
    SELECT run_id, CAST(:token AS text), 1, statement_timestamp(),
           statement_timestamp() + CAST(:ttl AS interval)
    FROM candidate
    ON CONFLICT (run_id) DO UPDATE
        SET owner_id = excluded.owner_id, generation = run_leases.generation + 1,
            heartbeat_at = excluded.heartbeat_at, expires_at = excluded.expires_at
        WHERE run_leases.expires_at <= statement_timestamp()
    RETURNING run_id, heartbeat_at, expires_at
)
UPDATE jobs j SET
    status = 'running', attempts = j.attempts + 1, lease_token = CAST(:token AS uuid),
    locked_by = :worker_id, heartbeat_at = o.heartbeat_at, lease_expires_at = o.expires_at,
    updated_at = o.heartbeat_at, trace_id = NULL, error_code = NULL
FROM candidate c JOIN owner o USING (run_id)
WHERE j.job_id = c.job_id
RETURNING j.job_id, j.run_id, j.kind, j.attempts, j.max_attempts, j.payload, j.lease_token
