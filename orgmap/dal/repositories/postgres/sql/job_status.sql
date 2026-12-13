SELECT job_id, run_id, kind, status, attempts, max_attempts, run_after,
       created_at, updated_at, finished_at, error_code, trace_id
FROM jobs WHERE job_id = :job_id
