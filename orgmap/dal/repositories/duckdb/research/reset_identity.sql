UPDATE work_queue SET status='superseded' WHERE person_id=$person AND status IN ('claimed','open');
