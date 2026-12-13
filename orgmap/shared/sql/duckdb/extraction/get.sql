SELECT q.conversation_id, q.pair_id, q.position, q.batch_date, q.rendered, q.tags,
       c.account_a, c.account_b, (SELECT source_id FROM sources WHERE kind = 'transcript')
FROM extraction_queue q JOIN conversations c USING (conversation_id)
WHERE q.conversation_id = ?
