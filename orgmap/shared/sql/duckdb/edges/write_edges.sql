INSERT INTO graph_edges (layer, params_hash, src, dst, weight, n, minutes)
SELECT ?, ?, unnest(?::VARCHAR[]), unnest(?::VARCHAR[]), unnest(?::DOUBLE[]),
       unnest(?::BIGINT[]), unnest(?::DOUBLE[])
