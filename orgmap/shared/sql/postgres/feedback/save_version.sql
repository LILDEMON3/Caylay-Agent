INSERT INTO versions (version_id,kind,name,body,purpose,parent_id,base_id,diff,status,created_by,metrics)
VALUES (:version_id,:kind,:name,:body,:purpose,:parent_id,:base_id,:diff,:status,:created_by,CAST(:metrics AS jsonb))
ON CONFLICT (version_id) DO NOTHING
