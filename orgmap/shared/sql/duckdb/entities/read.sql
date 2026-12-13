SELECT c.claim_id, c.value, c.hints->>'unit_hint', c.hints->>'function_hint', c.hints->>'level_hint'
FROM claims c
WHERE c.section = 'mentions' AND c.status = 'verified'
ORDER BY c.claim_id
