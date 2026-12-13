INSERT INTO runs (run_id, versions, params)
VALUES (:run_id, CAST(:versions AS jsonb), CAST(:params AS jsonb))
ON CONFLICT (run_id) DO NOTHING RETURNING run_id
