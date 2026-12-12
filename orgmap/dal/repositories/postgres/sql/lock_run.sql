SELECT run_id, status, params FROM runs WHERE run_id = :run_id FOR UPDATE
