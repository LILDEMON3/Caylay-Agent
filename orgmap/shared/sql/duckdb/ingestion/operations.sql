-- name: register
INSERT INTO sources(source_id, kind, config) VALUES (?, ?, ?) ON CONFLICT DO NOTHING;
-- name: sources
SELECT config FROM sources WHERE enabled ORDER BY kind;
-- name: batch
INSERT INTO query_batches(batch_id, round, account_ids) VALUES (?, ?, ?) ON CONFLICT DO NOTHING;
-- name: state
SELECT source_id, scope, cursor, last_success_at, error, done FROM sync_state
WHERE source_id = ? AND scope = ?;
-- name: progress
SELECT source_id, scope, cursor, last_success_at, error, done FROM sync_state
ORDER BY source_id, scope LIMIT ? OFFSET ?;
-- name: payload
INSERT INTO raw_payloads(source_id, request_meta, body) VALUES (?, ?, ?);
-- name: batch_progress
UPDATE query_batches SET n_rows = n_rows + ?, status = ? WHERE batch_id = ?;
-- name: fail
UPDATE sync_state SET error = ? WHERE source_id = ? AND scope = ? AND NOT done;
-- name: fail_batch
UPDATE query_batches SET status = 'failed' WHERE batch_id = ? AND status <> 'done';
-- name: batches
SELECT * FROM query_batches ORDER BY requested_at, batch_id LIMIT ? OFFSET ?;
-- name: accounts
SELECT account_id, observation, first_queried_batch FROM accounts
ORDER BY account_id LIMIT ? OFFSET ?;
-- name: session
SELECT * FROM conversations WHERE conversation_id = ?;
-- name: pending
SELECT conversation_id FROM transcript_jobs WHERE sync_key = ? AND NOT done
ORDER BY conversation_id LIMIT ?;
-- name: target
SELECT c.* FROM conversations c JOIN transcript_jobs j USING(conversation_id)
WHERE j.sync_key = ? AND NOT j.done AND c.conversation_id = ?;
-- name: claim
UPDATE transcript_jobs SET done = true WHERE sync_key = ? AND conversation_id = ?
AND NOT done RETURNING conversation_id;
-- name: received
UPDATE conversations SET transcript_status = 'received' WHERE conversation_id = ?;
-- name: clear
DELETE FROM transcript_segments WHERE conversation_id = ?;
-- name: seen
INSERT INTO seen_cursors VALUES (?, sha256(?)) ON CONFLICT DO NOTHING RETURNING batch_id;
