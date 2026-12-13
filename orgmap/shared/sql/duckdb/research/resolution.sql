SELECT * FROM work_queue WHERE question='mention' AND person_id=$cluster
AND status='claimed' AND claimed_by=$actor AND lease_until>current_timestamp;
