DELETE FROM endpoints;
DELETE FROM endpoint_usage;
CREATE TEMP TABLE uses AS
SELECT endpoint_a AS endpoint_id, account_a AS account_id, started_at, ended_at, conversation_id
FROM conversations WHERE endpoint_a IS NOT NULL
UNION
SELECT endpoint_b, account_b, started_at, ended_at, conversation_id
FROM conversations WHERE endpoint_b IS NOT NULL;

INSERT INTO endpoint_usage
SELECT account_id, endpoint_id, min(started_at), max(ended_at), count(*)
FROM uses GROUP BY account_id, endpoint_id;
