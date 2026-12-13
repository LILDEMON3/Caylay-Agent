INSERT INTO extracted
SELECT conversation_id, ?, rendered_hash, ? FROM pending_extraction WHERE conversation_id = ?
