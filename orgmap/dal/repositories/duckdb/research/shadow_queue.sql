INSERT INTO work_queue(person_id,question,round)
SELECT $person, 'identity',1 WHERE NOT EXISTS (
    SELECT * FROM work_queue WHERE person_id=$person AND question='identity'
);
