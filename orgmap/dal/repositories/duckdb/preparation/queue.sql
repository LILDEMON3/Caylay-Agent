SELECT conversation_id, pair_id, position, batch_date FROM extraction_queue
ORDER BY position LIMIT ? OFFSET ?;
