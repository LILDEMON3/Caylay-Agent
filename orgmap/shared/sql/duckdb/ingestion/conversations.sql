INSERT INTO conversations BY NAME
SELECT * EXCLUDE(direction, ord) FROM incoming
QUALIFY row_number() OVER (PARTITION BY conversation_id ORDER BY ord) = 1
ON CONFLICT (conversation_id) DO NOTHING;
