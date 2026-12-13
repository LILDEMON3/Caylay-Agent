-- A reversed view is equivalent only if the endpoints reverse with the accounts.
SELECT count(*) FROM incoming i JOIN conversations c USING(conversation_id)
WHERE i.started_at <> c.started_at OR i.ended_at <> c.ended_at OR NOT (
    (i.account_a, i.account_b, i.endpoint_a, i.endpoint_b)
       IS NOT DISTINCT FROM (c.account_a, c.account_b, c.endpoint_a, c.endpoint_b)
    OR (i.account_a, i.account_b, i.endpoint_a, i.endpoint_b)
       IS NOT DISTINCT FROM (c.account_b, c.account_a, c.endpoint_b, c.endpoint_a)
);
