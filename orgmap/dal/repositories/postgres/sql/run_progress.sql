SELECT c.work_key AS job_id, c.stage,
       CASE WHEN c.progress ->> 'status' = 'running' AND j.status IN ('failed','cancelled')
            THEN j.status ELSE c.progress ->> 'status' END AS status,
       c.generation AS attempt, c.updated_at
FROM run_checkpoints c JOIN jobs j ON j.run_id = c.run_id AND j.job_id::text = c.work_key
WHERE c.run_id = :run_id AND c.progress ->> 'type' = 'job_stage'
ORDER BY c.updated_at, c.stage
