SELECT verdict_id, person_id, question, value, confidence, reasoning,
       evidence, alternatives, trace_id, created_at, source, checker_result
FROM verdicts WHERE status='accepted'
ORDER BY created_at, verdict_id
