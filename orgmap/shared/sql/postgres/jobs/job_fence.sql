-- Hold row locks to commit so a simultaneous takeover cannot publish first.
SELECT true
FROM jobs j JOIN run_leases l USING (run_id) JOIN runs r USING (run_id)
WHERE j.job_id = :job_id AND j.run_id = :run_id
  AND j.status = 'running' AND r.status = 'running'
  AND j.lease_token = :token AND l.owner_id = CAST(:token AS text)
  AND j.lease_expires_at > clock_timestamp() AND l.expires_at > clock_timestamp()
FOR SHARE OF j, l, r
