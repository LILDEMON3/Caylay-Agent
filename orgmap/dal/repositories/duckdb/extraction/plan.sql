CREATE OR REPLACE TABLE pending_extraction AS
SELECT q.conversation_id, q.position, q.batch_date, sha256(q.rendered) rendered_hash
FROM extraction_queue q LEFT JOIN extracted e USING (conversation_id)
WHERE e.conversation_id IS NULL OR e.prompt_version <> ? OR e.rendered_hash <> sha256(q.rendered)
