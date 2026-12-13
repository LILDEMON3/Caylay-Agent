WITH next_page AS (
    SELECT conversation_id FROM pending_extraction
    WHERE batch_date = (SELECT min(batch_date) FROM pending_extraction)
    ORDER BY position LIMIT ?
)
SELECT q.conversation_id, q.pair_id, q.position, q.batch_date, q.rendered, q.tags,
       c.account_a, c.account_b, (SELECT source_id FROM sources WHERE kind = 'transcript')
FROM extraction_queue q JOIN conversations c USING (conversation_id)
JOIN next_page USING (conversation_id)
ORDER BY q.position
