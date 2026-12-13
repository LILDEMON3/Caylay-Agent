INSERT INTO investigations (investigation_id,item_id,origin,parent_id,depth,assignment,status)
VALUES ($id,$item,$origin,$parent,$depth,$assignment,'pending') ON CONFLICT DO NOTHING;
