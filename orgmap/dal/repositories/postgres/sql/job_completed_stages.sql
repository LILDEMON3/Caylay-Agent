SELECT stage FROM run_checkpoints
WHERE run_id = :run_id AND work_key = CAST(:job_id AS text)
  AND progress ->> 'type' = 'job_stage' AND progress ->> 'status' = 'succeeded'
