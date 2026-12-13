CREATE TEMP TABLE shared_lines AS
SELECT m.cluster_id, y.account_id, list(DISTINCT y.endpoint_id ORDER BY y.endpoint_id) AS devices
FROM (SELECT DISTINCT cluster_id, mentioner FROM mentions) m
JOIN endpoint_usage x ON x.account_id = m.mentioner
JOIN endpoint_usage y ON x.endpoint_id = y.endpoint_id AND x.account_id <> y.account_id
JOIN endpoints e ON x.endpoint_id = e.endpoint_id AND NOT e.is_shared
GROUP BY m.cluster_id, y.account_id
