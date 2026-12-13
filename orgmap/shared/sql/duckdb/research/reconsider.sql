INSERT INTO work_queue(item_id,person_id,question,round,detail)
SELECT 'expansion:' || $number::VARCHAR || ':' || person_id,person_id,'relation_to_unit',2,
       'Reassess membership with the newly observed traffic'
FROM persons WHERE merged_into IS NULL
AND person_id IN (SELECT person_id FROM work_queue WHERE question='relation_to_unit')
ON CONFLICT DO NOTHING;
