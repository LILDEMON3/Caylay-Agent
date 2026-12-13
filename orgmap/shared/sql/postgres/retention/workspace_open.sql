SELECT EXISTS (
    SELECT FROM runs r WHERE r.run_id = :run_id
    AND NOT EXISTS (
        SELECT FROM cleanup_tasks t WHERE t.run_id = r.run_id AND t.completed_at IS NOT NULL
        AND t.category IN ('workspace', 'recovery')
    )
)
