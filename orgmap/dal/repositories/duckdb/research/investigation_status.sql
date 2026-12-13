UPDATE investigations SET status=$state, report=$report,
    attempts=attempts+IF($state='running',1,0), updated_at=current_timestamp
WHERE investigation_id=$id AND item_id=$item AND status <> 'complete';
