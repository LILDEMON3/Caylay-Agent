INSERT INTO accounts (account_id, observation, first_queried_batch)
SELECT unnest(account_ids), 'full', batch_id FROM query_batches WHERE batch_id = $batch
ON CONFLICT(account_id) DO UPDATE SET
    observation = 'full',
    first_queried_batch = coalesce(accounts.first_queried_batch, excluded.first_queried_batch);
