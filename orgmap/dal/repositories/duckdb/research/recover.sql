UPDATE work_queue SET lease_until=current_timestamp+$lease*INTERVAL '1 second'
WHERE status='claimed' AND starts_with(claimed_by,$prefix) AND round<=$max_round
RETURNING item_id,person_id,question,round,priority,detail,attempts,claimed_by;
