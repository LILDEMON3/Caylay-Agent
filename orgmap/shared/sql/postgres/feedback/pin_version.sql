UPDATE runs SET versions=versions || jsonb_build_object(CAST(:key AS text),CAST(:id AS text))
WHERE run_id=:run_id AND NOT jsonb_exists(versions,:key)
