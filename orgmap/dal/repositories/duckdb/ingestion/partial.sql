INSERT INTO accounts(account_id)
SELECT account_id FROM (SELECT account_a AS account_id FROM incoming UNION SELECT account_b FROM incoming)
ON CONFLICT DO NOTHING;
