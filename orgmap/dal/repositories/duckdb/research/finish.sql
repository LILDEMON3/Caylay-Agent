UPDATE work_queue SET status=$state,detail=$detail,lease_until=NULL,
    claimed_by=CASE WHEN $state='open' THEN NULL ELSE claimed_by END WHERE item_id=$item;
