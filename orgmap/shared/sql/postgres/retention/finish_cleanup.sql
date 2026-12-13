WITH edges AS (DELETE FROM graph_edges WHERE run_id = :run_id)
UPDATE cleanup_tasks SET completed_at = clock_timestamp()
WHERE run_id = :run_id AND category = :category
