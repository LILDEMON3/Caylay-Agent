SELECT count(*) FROM graph_edges
WHERE run_id = :run_id AND layer = :layer AND params_hash = :params_hash
