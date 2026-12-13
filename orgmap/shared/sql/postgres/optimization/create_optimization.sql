INSERT INTO optimization_runs(opt_id,run_id,record,max_calls,seconds)
VALUES (:opt_id,:run_id,CAST(:record AS jsonb),:max_calls,:seconds)
