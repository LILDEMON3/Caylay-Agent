WITH latest AS (
    SELECT person_id, value, confidence FROM verdicts
    WHERE question='relation_to_unit' AND status='accepted'
    QUALIFY row_number() OVER(PARTITION BY person_id ORDER BY created_at DESC, verdict_id)=1
)
SELECT a.account_id, a.observation, s.origin, g.community, v.value, v.confidence
FROM accounts a LEFT JOIN seeds s USING(account_id)
LEFT JOIN graph_communities g USING(account_id)
LEFT JOIN account_person p USING(account_id)
LEFT JOIN latest v USING(person_id)
WHERE s.origin IS NOT NULL OR v.person_id IS NOT NULL
ORDER BY v.confidence='high' DESC NULLS LAST, a.account_id;
