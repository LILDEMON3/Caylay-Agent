UPDATE verdicts SET status='superseded'
WHERE question='relation_to_unit' AND status='accepted' AND source='agent';
