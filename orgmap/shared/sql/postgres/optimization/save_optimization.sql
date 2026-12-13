UPDATE optimization_runs SET record=CAST(:record AS jsonb),started_at=coalesce(started_at,clock_timestamp())
WHERE run_id=:run_id AND opt_id=:opt_id RETURNING opt_id
