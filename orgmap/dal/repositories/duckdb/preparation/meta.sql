INSERT INTO conversation_meta
WITH counts AS (
    SELECT conversation_id, count(*) AS n, count(*) FILTER (WHERE keep) AS kept
    FROM segment_filter GROUP BY conversation_id
)
SELECT c.conversation_id, c.starter_account, c.duration_s, coalesce(s.n, 0),
       hour(c.started_at AT TIME ZONE 'UTC'), isodow(c.started_at AT TIME ZONE 'UTC'),
       coalesce(s.kept, 0) > 0 AND c.duration_s >= $minimum
           AND ($cutoff::DATE IS NULL OR (c.started_at AT TIME ZONE 'UTC')::DATE <= $cutoff),
       sha256(to_json([least(c.account_a, c.account_b), greatest(c.account_a, c.account_b)])),
       coalesce(s.kept, 0)
FROM conversations c LEFT JOIN counts s USING (conversation_id);
