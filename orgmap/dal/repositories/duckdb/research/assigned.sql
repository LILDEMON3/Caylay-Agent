SELECT item_id,person_id,question,round,detail,attempts FROM work_queue
WHERE claimed_by=$actor AND status='claimed';
