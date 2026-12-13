SELECT src, dst, weight, n, minutes FROM graph_edges
WHERE layer = ? AND params_hash = ? ORDER BY src, dst
