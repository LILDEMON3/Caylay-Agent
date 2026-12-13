UPDATE runs
SET status = :status,
    finished_at = CASE WHEN :status IN ('completed', 'failed') THEN clock_timestamp() END
WHERE run_id = :run_id AND status <> 'cancelled' AND (status <> 'paused' OR :status = 'queued')
