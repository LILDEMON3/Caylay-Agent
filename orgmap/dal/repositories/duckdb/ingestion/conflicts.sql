UPDATE conversations c SET starter_account = NULL
FROM incoming i
WHERE c.conversation_id = i.conversation_id AND c.starter_account <> i.starter_account
RETURNING c.conversation_id;
