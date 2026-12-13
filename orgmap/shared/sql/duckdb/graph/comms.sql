-- Both parties talked to one another, irrespective of who initiated.
INSERT INTO graph_layers
WITH directed AS (
    SELECT period, account_a AS src, account_b AS dst, seconds FROM graph_sessions
    UNION ALL
    SELECT period, account_b, account_a, seconds FROM graph_sessions
), pairs AS (
    SELECT coalesce(period, '') AS window_id, src, dst, count(*) AS n,
           sum(seconds::DECIMAL(20,6)) / 60 AS minutes
    FROM directed GROUP BY GROUPING SETS ((period, src, dst), (src, dst))
)
SELECT window_id, 'comms', src, dst, n / count(*) OVER (PARTITION BY window_id, dst),
       n, minutes
FROM pairs
