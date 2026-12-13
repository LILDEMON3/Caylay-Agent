INSERT INTO persons(person_id,kind,display_name)
SELECT account_id, 'account', display_name FROM accounts ON CONFLICT DO NOTHING;
INSERT INTO account_person
SELECT account_id,account_id FROM accounts ON CONFLICT DO NOTHING;
INSERT INTO mention_groups SELECT mention_id,cluster_id FROM mentions ON CONFLICT DO NOTHING;
UPDATE work_queue SET status='open',claimed_by=NULL,lease_until=NULL
WHERE status='claimed' AND starts_with(claimed_by,'http:') AND lease_until < current_timestamp;
