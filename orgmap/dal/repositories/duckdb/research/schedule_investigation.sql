INSERT INTO investigations (investigation_id,item_id,assignment,status)
VALUES ($id,$item,$assignment,'pending') ON CONFLICT DO NOTHING;
