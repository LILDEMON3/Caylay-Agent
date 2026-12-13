CREATE OR REPLACE TEMP TABLE graph_selection AS
WITH grouped AS (
    SELECT src, dst, sum(weight * w.factor ORDER BY layer) AS weight,
           max(n) AS n, max(minutes) AS minutes
    FROM graph_layers
    JOIN (SELECT key AS layer, value::DOUBLE AS factor FROM json_each($combination)) w
         USING (layer)
    WHERE period = $period AND factor > 0
      AND (n >= $min_count OR layer = 'endpoints')
      AND src IN (SELECT account_id FROM graph_pool)
      AND dst IN (SELECT account_id FROM graph_pool)
    GROUP BY src, dst
)
SELECT * FROM grouped WHERE weight > 0
