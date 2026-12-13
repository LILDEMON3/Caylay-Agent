WITH directions AS (
    SELECT CASE WHEN type IN ('manages','approves','assigns_work') THEN object ELSE person_id END AS report,
           CASE WHEN type IN ('manages','approves','assigns_work') THEN person_id ELSE object END AS manager,
           msg_id
    FROM v_person_claims
    WHERE type IN ('manages','approves','assigns_work','reports_to','asks_permission_from','escalates_to')
)
SELECT manager,count(DISTINCT msg_id) AS support FROM directions
JOIN persons p ON p.person_id=manager AND p.merged_into IS NULL
WHERE report=$person AND manager<>report GROUP BY manager ORDER BY support DESC,manager LIMIT 5;
