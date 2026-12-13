SELECT job_id, payload = CAST(:payload AS jsonb) AS same_request
FROM jobs WHERE run_id = :run_id AND kind = :kind AND work_key = :work_key
