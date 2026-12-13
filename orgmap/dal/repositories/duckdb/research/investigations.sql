SELECT investigation_id, assignment, status, attempts, report FROM investigations
WHERE item_id=$item ORDER BY investigation_id;
