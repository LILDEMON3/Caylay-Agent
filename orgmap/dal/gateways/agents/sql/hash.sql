UPDATE runs SET versions=jsonb_set(versions, '{research_hash}', to_jsonb(CAST(:digest AS text)))
WHERE run_id=:run_id AND (versions->>'research_hash' IS NULL OR versions->>'research_hash'=:digest)
RETURNING run_id;
