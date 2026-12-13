UPDATE jobs SET trace_id = :trace_id
WHERE job_id = :job_id AND run_id = :run_id AND lease_token = :token
