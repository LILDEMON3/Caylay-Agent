SELECT kind, work_key, payload, max_attempts
FROM jobs WHERE run_id = :run_id AND job_id = :job_id
