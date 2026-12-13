WITH pending AS (
    SELECT ticket FROM agent_interrupts
    UNION ALL SELECT 'expansion/' || round FROM expansion_rounds WHERE stop_reason='approval'
)
SELECT f.*, f.kind='approval' AND EXISTS (
    SELECT 1 FROM pending
    WHERE ticket = json_extract_string(try_cast(f.body AS JSON), '$.research_thread')
) AS pending
FROM findings f WHERE ($kind IS NULL OR f.kind=$kind)
ORDER BY created_at DESC, finding_id LIMIT 50 OFFSET $offset
