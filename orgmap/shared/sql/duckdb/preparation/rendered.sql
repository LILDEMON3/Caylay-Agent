SELECT conversation_id, pair_id, position, batch_date, rendered, tags
FROM extraction_queue WHERE conversation_id = ?;
