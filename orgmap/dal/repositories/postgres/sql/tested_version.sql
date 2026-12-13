SELECT EXISTS (
    SELECT 1 FROM runs JOIN tree_snapshots USING(run_id)
    WHERE status='completed' AND versions ->> :key = :id
)
