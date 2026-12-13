SELECT c.subject AS person_id,c.object,c.type,c.value,c.grade,e.msg_id,e.quote,c.claim_id
FROM claims c JOIN evidence e USING(claim_id)
WHERE c.status='verified' AND (c.subject=$person OR c.object=$person)
QUALIFY row_number() OVER (PARTITION BY c.type ORDER BY e.msg_id,e.quote,c.claim_id)<=3
ORDER BY c.type,e.msg_id LIMIT 30;
