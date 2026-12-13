SELECT verdict_id,person_id,question,value,confidence,reasoning,evidence FROM verdicts
WHERE status='pending' ORDER BY created_at,verdict_id LIMIT 1;
