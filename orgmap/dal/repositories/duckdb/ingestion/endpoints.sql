-- Merge adjacent rows of one user before testing overlap. A long same-user
-- interval must not hide an earlier overlapping interval from another user.
INSERT INTO endpoints
WITH changes AS (
    SELECT *, lag(account_id) OVER w IS DISTINCT FROM account_id AS changed
    FROM uses WHERE ended_at > started_at
    WINDOW w AS (PARTITION BY endpoint_id ORDER BY started_at, account_id, conversation_id)
), numbered AS (
    SELECT *, sum(changed::INTEGER) OVER (
        PARTITION BY endpoint_id ORDER BY started_at, account_id, conversation_id
    ) AS block_number FROM changes
), blocks AS (
    SELECT endpoint_id, block_number, min(started_at) AS first_start, max(ended_at) AS last_end
    FROM numbered GROUP BY endpoint_id, block_number
), concurrent_use AS (
    SELECT DISTINCT endpoint_id FROM blocks
    QUALIFY lag(last_end) OVER (PARTITION BY endpoint_id ORDER BY block_number) > first_start
)
SELECT u.endpoint_id, count(*), count(*) > $max_users OR o.endpoint_id IS NOT NULL,
       CASE WHEN o.endpoint_id IS NOT NULL THEN 'overlap'
            WHEN count(*) > $max_users THEN 'high_count' END
FROM endpoint_usage u LEFT JOIN concurrent_use o USING (endpoint_id)
GROUP BY u.endpoint_id, o.endpoint_id;
