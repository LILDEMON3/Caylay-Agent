UPDATE work_queue SET status='claimed',claimed_by=$actor,attempts=attempts+1,
    lease_until=current_timestamp+$lease*INTERVAL '1 second'
WHERE item_id IN (
    SELECT item_id FROM work_queue
    WHERE status='open' AND round=(SELECT min(round) FROM work_queue WHERE status IN ('open','claimed'))
    AND ($question IS NULL OR question=$question) AND round <= $max_round
    ORDER BY priority DESC,person_id,question,item_id LIMIT $n
) RETURNING item_id,person_id,question,round,priority,detail,attempts;
