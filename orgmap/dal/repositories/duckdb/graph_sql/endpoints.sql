INSERT INTO graph_layers
WITH activity AS (
    SELECT period, account_a AS account_id, endpoint_a AS endpoint_id FROM graph_sessions
    UNION ALL
    SELECT period, account_b, endpoint_b FROM graph_sessions
), users AS (
    SELECT coalesce(period, '') AS window_id, account_id, endpoint_id
    FROM activity JOIN endpoints USING (endpoint_id)
    WHERE NOT is_shared
    GROUP BY GROUPING SETS ((period, account_id, endpoint_id), (account_id, endpoint_id))
), frequencies AS (
    SELECT *, count(*) OVER (PARTITION BY window_id, endpoint_id) AS n_users FROM users
)
SELECT a.window_id, 'endpoints', a.account_id, b.account_id,
       sum(1 / ln(1 + a.n_users) ORDER BY a.endpoint_id), count(*), 0
FROM frequencies a JOIN users b USING (window_id, endpoint_id)
WHERE a.account_id <> b.account_id GROUP BY a.window_id, a.account_id, b.account_id
