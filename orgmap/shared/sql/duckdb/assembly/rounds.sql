SELECT account_id, min(round)
FROM (SELECT unnest(account_ids) AS account_id, round FROM query_batches)
GROUP BY account_id ORDER BY account_id
