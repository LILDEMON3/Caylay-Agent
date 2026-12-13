INSERT INTO findings(author,person_id,kind,body,verdict_id,reply_to)
VALUES ($actor,$person,$kind,$body,$verdict,$reply) RETURNING finding_id;
