-- Keep the original resolution evidence even when the linked person later merged.
SELECT d.subject, d.decision_id, d.reasoning, d.evidence
FROM entity_decisions d JOIN cluster_links l ON l.cluster_id=d.subject
WHERE d.decision IN ('link_to_account','new_shadow_person')
QUALIFY row_number() OVER (PARTITION BY d.subject ORDER BY d.created_at DESC,d.decision_id)=1;
