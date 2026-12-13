INSERT INTO pair_timelines
SELECT q.pair_id, least(c.account_a, c.account_b), greatest(c.account_a, c.account_b),
       min(c.started_at), max(c.ended_at),
       list(q.conversation_id ORDER BY q.position), count(*)
FROM extraction_queue q JOIN conversations c USING (conversation_id)
GROUP BY q.pair_id, least(c.account_a, c.account_b), greatest(c.account_a, c.account_b);
