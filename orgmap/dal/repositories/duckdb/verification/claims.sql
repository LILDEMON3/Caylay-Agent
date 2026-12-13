SELECT claim_id, source, section, type, subject, object, value, strength, evidence, note
FROM claims_raw WHERE conversation_id = ? ORDER BY claim_id
