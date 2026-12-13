INSERT INTO graph_edges (run_id, layer, params_hash, src, dst, weight, n, minutes)
SELECT :run_id, :layer, :params_hash, *
FROM unnest(CAST(:src AS text[]), CAST(:dst AS text[]), CAST(:weight AS double precision[]),
            CAST(:n AS bigint[]), CAST(:minutes AS double precision[]))
