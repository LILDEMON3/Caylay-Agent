DELETE FROM extracted WHERE conversation_id IN (SELECT conversation_id FROM pending_extraction)
   OR conversation_id NOT IN (SELECT conversation_id FROM extraction_queue);
DELETE FROM claims_raw WHERE conversation_id NOT IN (SELECT conversation_id FROM extracted);
DELETE FROM segment_acts WHERE conversation_id NOT IN (SELECT conversation_id FROM extracted);
