SELECT account_id FROM seeds WHERE origin <> 'input' AND $include_expansion
UNION SELECT unnest($accepted::VARCHAR[]) ORDER BY account_id
