CREATE TEMP TABLE nearby AS
WITH contacts AS (
    SELECT account_a AS mentioner, account_b AS account_id, started_at, conversation_id
    FROM conversations UNION ALL
    SELECT account_b, account_a, started_at, conversation_id FROM conversations
)
SELECT m.cluster_id, c.account_id, count(DISTINCT c.conversation_id) AS conversations,
       min(abs(epoch(c.started_at - m.started_at))) AS closest_seconds,
       list(DISTINCT m.mentioner ORDER BY m.mentioner) AS contacted
FROM mentions m JOIN contacts c ON m.mentioner = c.mentioner
WHERE m.conversation_id <> c.conversation_id
  AND abs(epoch(c.started_at - m.started_at)) <= ? * 3600
GROUP BY m.cluster_id, c.account_id
