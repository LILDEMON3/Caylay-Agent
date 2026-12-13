SELECT DISTINCT q.position, q.conversation_id
FROM extraction_queue q JOIN claims_raw USING (conversation_id)
WHERE q.position > ? ORDER BY q.position LIMIT 256
