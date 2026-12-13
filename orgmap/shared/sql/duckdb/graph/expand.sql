INSERT INTO graph_pool
SELECT dst FROM graph_layers
WHERE period = ? AND layer = 'comms' AND src IN (SELECT account_id FROM graph_pool)
EXCEPT SELECT account_id FROM graph_pool
