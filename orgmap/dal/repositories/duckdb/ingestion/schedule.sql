INSERT INTO transcript_jobs(sync_key, conversation_id)
SELECT $key, c.conversation_id
FROM conversations c
JOIN accounts a ON c.account_a = a.account_id
JOIN accounts b ON c.account_b = b.account_id
WHERE c.transcript_status = 'pending'
  AND (a.observation = 'full' OR b.observation = 'full')
  AND ($start_at::TIMESTAMPTZ IS NULL OR c.started_at >= $start_at)
  AND ($end_at::TIMESTAMPTZ IS NULL OR c.started_at < $end_at)
ON CONFLICT DO NOTHING;
