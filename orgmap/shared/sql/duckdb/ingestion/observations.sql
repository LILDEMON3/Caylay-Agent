INSERT INTO conversation_observations BY NAME
SELECT DISTINCT i.conversation_id, i.account_a AS queried_account,
       $batch AS batch_id, i.direction AS raw_direction,
       c.starter_account IS DISTINCT FROM i.starter_account AS direction_conflict
FROM incoming i JOIN conversations c USING(conversation_id)
ON CONFLICT DO NOTHING;
