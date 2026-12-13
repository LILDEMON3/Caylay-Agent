CREATE OR REPLACE TABLE graph_time AS
SELECT coalesce(period, '') AS window_id, least(account_a, account_b) AS a,
       greatest(account_a, account_b) AS b, count(*) AS total,
       count(*) FILTER (WHERE isodow(start_utc) <= 5 AND hour(start_utc) >= ?
                        AND hour(start_utc) < ?) AS working
FROM graph_sessions
GROUP BY GROUPING SETS ((period, a, b), (a, b))
