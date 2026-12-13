INSERT INTO run_checkpoints (run_id, stage, work_key, generation, progress)
VALUES (:run_id, :stage, CAST(:job_id AS text), :attempt,
        jsonb_build_object('type', 'job_stage', 'status', CAST(:status AS text)))
ON CONFLICT (run_id, stage, work_key) DO UPDATE
    SET generation = excluded.generation, progress = excluded.progress,
        updated_at = clock_timestamp()
