SELECT work_key AS job_id, stage, progress ->> 'status' AS status,
       generation AS attempt, updated_at
FROM run_checkpoints
WHERE run_id = :run_id AND progress ->> 'type' = 'job_stage'
ORDER BY updated_at, stage
