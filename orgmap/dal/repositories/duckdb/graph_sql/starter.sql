INSERT INTO graph_layers
WITH sessions AS (
    SELECT period, starter_account AS src, seconds,
           CASE WHEN starter_account = account_a THEN account_b ELSE account_a END AS dst
    FROM graph_sessions WHERE starter_account IN (account_a, account_b)
)
SELECT coalesce(period, ''), 'starter', src, dst, count(*), count(*),
       sum(seconds::DECIMAL(20,6)) / 60
FROM sessions GROUP BY GROUPING SETS ((period, src, dst), (src, dst))
