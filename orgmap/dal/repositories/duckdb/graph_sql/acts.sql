INSERT INTO graph_layers
WITH weights AS (
    SELECT key AS act, value::DOUBLE AS power
    FROM graph_act_weights, json_each(weights) WHERE version = ?
), spoken AS (
    SELECT s.period, a.msg_id, s.conversation_id, t.speaker_account AS src, w.power,
           CASE a.addressee WHEN 'a' THEN s.account_a WHEN 'b' THEN s.account_b
                WHEN 'all' THEN IF(t.speaker_account = s.account_a, s.account_b, s.account_a)
           END AS dst
    FROM segment_acts a JOIN transcript_segments t USING (msg_id)
    JOIN graph_sessions s ON s.conversation_id = t.conversation_id
    JOIN weights w ON w.act = a.act
    WHERE t.speaker_account IN (s.account_a, s.account_b) AND w.power > 0
)
SELECT coalesce(period, ''), 'acts', src, dst, sum(power ORDER BY msg_id),
       count(DISTINCT conversation_id), 0
FROM spoken WHERE src <> dst GROUP BY GROUPING SETS ((period, src, dst), (src, dst))
