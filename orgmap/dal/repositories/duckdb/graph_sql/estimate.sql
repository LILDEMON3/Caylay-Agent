SELECT (SELECT count(*) FROM graph_pool), count(*),
       coalesce(sum(octet_length(encode(src)) + octet_length(encode(dst))), 0)
FROM graph_selection
