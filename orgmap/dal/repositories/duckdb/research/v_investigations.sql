SELECT i.investigation_id, i.item_id, w.person_id, w.question, i.origin, i.parent_id, i.depth, i.assignment, i.status,
       i.attempts, i.updated_at, i.report
FROM investigations i JOIN work_queue w USING (item_id)
WHERE ($item IS NULL OR i.item_id=$item)
ORDER BY i.updated_at DESC, i.investigation_id LIMIT 50 OFFSET $offset;
