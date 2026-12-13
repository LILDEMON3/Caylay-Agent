-- Issue each question once. Unresolved work is a closed record too.
WITH seed_people AS (
    SELECT DISTINCT person_id FROM seeds JOIN account_person USING(account_id)
), candidates AS (
    SELECT person_id FROM seed_people
    UNION SELECT person_id FROM cluster_links
    UNION SELECT person_id FROM persons WHERE kind='shadow' AND merged_into IS NULL
    UNION SELECT ap.person_id FROM v_person_contacts c
        JOIN seeds s ON c.contact=s.account_id JOIN account_person ap ON ap.account_id=c.person_id
        GROUP BY ap.person_id HAVING sum(c.n) >= $boundary
), relations AS (
    SELECT person_id, value FROM verdicts
    WHERE question='relation_to_unit' AND status='accepted'
    QUALIFY row_number() OVER(PARTITION BY person_id ORDER BY created_at DESC)=1
), items AS (
    SELECT person_id,'identity' AS question,0 AS round,0 AS priority FROM seed_people
    UNION SELECT DISTINCT cluster_id,'mention',1,1 FROM v_mentions_of m
        WHERE m.person_id IS NULL AND EXISTS (
            SELECT 1 FROM transcript_segments t JOIN conversations v USING(conversation_id)
            WHERE t.msg_id=m.msg_id AND (v.account_a IN (SELECT account_id FROM seeds)
                OR v.account_b IN (SELECT account_id FROM seeds)))
    UNION SELECT person_id,'identity',1,0 FROM cluster_links
        WHERE person_id NOT IN (SELECT person_id FROM seed_people)
    UNION SELECT person_id,'relation_to_unit',2,0 FROM candidates
    UNION SELECT person_id,unnest(CASE
        WHEN value IN ('core_member','member') THEN ['unit','function','level','manager','works_on']
        WHEN value='higher_echelon' THEN ['unit','function','level','reports']
        WHEN value='same_function_other_unit' THEN ['unit','function','level']
        ELSE [] END),3, (SELECT count(*) FROM claims c WHERE c.object=r.person_id
            AND c.type IN ('reports_to','asks_permission_from','escalates_to') AND c.status='verified')::INTEGER
        FROM relations r JOIN persons USING(person_id) WHERE merged_into IS NULL AND $max_round >= 3
)
INSERT INTO work_queue(person_id,question,round,priority)
SELECT * FROM items i WHERE NOT EXISTS (
    SELECT 1 FROM work_queue q WHERE q.person_id=i.person_id AND q.question=i.question
);
