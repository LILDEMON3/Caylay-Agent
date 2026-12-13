SELECT person_id, list(DISTINCT question ORDER BY question)
FROM work_queue
WHERE status IN ('open','claimed','unresolved') AND person_id IS NOT NULL
GROUP BY person_id ORDER BY person_id
