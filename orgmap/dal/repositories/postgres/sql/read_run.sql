SELECT run_id, status, versions, params - 'seeds' AS params, params -> 'seeds' AS seeds,
       created_at, finished_at
FROM runs WHERE run_id = :run_id
FOR SHARE
