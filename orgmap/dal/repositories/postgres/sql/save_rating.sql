INSERT INTO ratings (rating_id,run_id,snapshot_id,target_type,target_id,label,comment,rater,facts)
VALUES (:rating_id,:run_id,:snapshot_id,:target_type,:target_id,:label,:comment,:rater,CAST(:facts AS jsonb))
RETURNING *
