SELECT item_id FROM work_queue WHERE item_id = ? AND status IN ('open', 'claimed')
