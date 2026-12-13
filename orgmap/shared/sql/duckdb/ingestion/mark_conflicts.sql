UPDATE conversation_observations SET direction_conflict = true
WHERE conversation_id IN (
    SELECT conversation_id FROM incoming JOIN conversations USING(conversation_id)
    WHERE conversations.starter_account IS NULL
);
