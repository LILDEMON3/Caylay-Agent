SELECT * FROM v_person_claims WHERE person_id=$person OR object=$person
QUALIFY row_number() OVER (PARTITION BY type ORDER BY msg_id,quote)<=3
ORDER BY type,msg_id LIMIT 30;
