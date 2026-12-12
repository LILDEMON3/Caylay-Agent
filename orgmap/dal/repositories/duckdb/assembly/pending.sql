WITH pending AS (
    SELECT person_id, question FROM work_queue WHERE status IN ('open','claimed','unresolved')
    UNION
    SELECT person_id, question FROM verdicts WHERE status IN ('flagged','pending','contested')
)
SELECT person_id, list(DISTINCT question ORDER BY question)
FROM pending WHERE person_id IS NOT NULL AND question <> 'mention'
GROUP BY person_id ORDER BY person_id
