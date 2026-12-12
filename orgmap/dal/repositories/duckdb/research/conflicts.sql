SELECT question,detail FROM work_queue WHERE person_id=$person AND status IN ('open','claimed')
AND detail IS NOT NULL LIMIT 10;
