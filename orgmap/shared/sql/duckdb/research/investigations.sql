SELECT investigation_id, origin, parent_id, depth, assignment, status, attempts, report FROM investigations
WHERE item_id=$item ORDER BY investigation_id;
