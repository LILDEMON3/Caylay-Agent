SELECT item_id,person_id,question,round,detail FROM work_queue
WHERE item_id=$item AND claimed_by=$actor AND status='claimed' AND lease_until>current_timestamp;
