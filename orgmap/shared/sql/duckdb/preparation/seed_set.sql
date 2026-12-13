INSERT INTO seed_sets VALUES ($seed_set_id, $accounts)
ON CONFLICT DO NOTHING;
