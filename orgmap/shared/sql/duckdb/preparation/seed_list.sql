INSERT INTO seeds
SELECT unnest($accounts::VARCHAR[]), $seed_set_id, $origin, $weight
ON CONFLICT DO NOTHING;
