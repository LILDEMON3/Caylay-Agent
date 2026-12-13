CREATE TEMP TABLE ordered AS
SELECT c.conversation_id, m.pair_id,
       row_number() OVER (ORDER BY c.started_at, c.conversation_id) AS position,
       (c.started_at AT TIME ZONE 'UTC')::DATE AS batch_date
FROM conversations c JOIN conversation_meta m USING (conversation_id)
WHERE m.eligible;
