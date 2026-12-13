INSERT INTO work_queue (item_id, person_id, question, detail)
VALUES (?, ?, ?, ?)
ON CONFLICT DO NOTHING RETURNING item_id
