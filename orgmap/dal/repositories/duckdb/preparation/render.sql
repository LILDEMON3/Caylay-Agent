-- JSON escaping keeps newlines and apparent speaker labels inside a single turn.
INSERT INTO extraction_queue
WITH chosen AS (
    SELECT * FROM ordered WHERE position BETWEEN $first AND $last
), lines AS (
    SELECT s.conversation_id, s.segment_index, 'm' || (s.segment_index + 1) AS tag,
           s.msg_id, CASE s.speaker_side WHEN 'a' THEN 'A' WHEN 'b' THEN 'B' ELSE '?' END AS alias,
           to_json(s.text) AS quoted
    FROM transcript_segments s JOIN chosen USING (conversation_id)
    JOIN segment_filter f USING (conversation_id, segment_index)
    WHERE f.keep
), grouped AS (
    SELECT conversation_id,
           string_agg('[' || tag || '] ' || alias || ': ' || quoted, chr(10)
                      ORDER BY segment_index) AS body,
           to_json(map(list(tag ORDER BY segment_index), list(msg_id ORDER BY segment_index))) AS tags
    FROM lines GROUP BY conversation_id
)
SELECT q.*, to_json(struct_pack(
            conversation_id := c.conversation_id,
            started_at := strftime(c.started_at AT TIME ZONE 'UTC', '%Y-%m-%dT%H:%M:%S.%fZ'),
            starter := CASE c.starter_account WHEN c.account_a THEN 'A'
                     WHEN c.account_b THEN 'B' ELSE '?' END,
            duration_s := c.duration_s, A := c.account_a, B := c.account_b
        )) || chr(10) || g.body,
        g.tags
FROM chosen q JOIN conversations c USING (conversation_id) JOIN grouped g USING (conversation_id);
