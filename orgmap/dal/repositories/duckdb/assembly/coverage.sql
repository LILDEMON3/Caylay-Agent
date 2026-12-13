SELECT p.person_id, p.kind = 'shadow' AS shadow,
       coalesce(bool_or(a.observation = 'partial'), false) AS partial
FROM persons p
LEFT JOIN account_person ap USING (person_id)
LEFT JOIN accounts a USING (account_id)
WHERE p.merged_into IS NULL
GROUP BY p.person_id, p.kind
