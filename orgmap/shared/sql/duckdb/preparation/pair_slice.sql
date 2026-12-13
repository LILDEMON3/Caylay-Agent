-- Prefix sums locate the requested character range before collecting any text.
-- The extra character lets the reader distinguish a full page from a final one.
WITH lengths AS (
    SELECT q.conversation_id, q.position, length(q.rendered) + 1 AS n
    FROM pair_timelines p JOIN extraction_queue q USING (pair_id)
    JOIN conversations c ON q.conversation_id = c.conversation_id
    WHERE p.account_a = least($a, $b) AND p.account_b = greatest($a, $b)
      AND ($start_at::TIMESTAMPTZ IS NULL OR c.started_at >= $start_at)
      AND ($end_at::TIMESTAMPTZ IS NULL OR c.started_at < $end_at)
), ranges AS (
    SELECT *, sum(n) OVER (ORDER BY position)::BIGINT AS stop_char FROM lengths
), pieces AS (
    SELECT r.position, substring(q.rendered || chr(10),
        greatest($start_char - (r.stop_char - r.n), 0) + 1,
        least(r.stop_char, $stop_char) - greatest($start_char, r.stop_char - r.n)
    ) AS piece
    FROM ranges r JOIN extraction_queue q USING (conversation_id)
    WHERE r.stop_char > $start_char AND r.stop_char - r.n < $stop_char
)
SELECT coalesce(string_agg(piece, '' ORDER BY position), '') FROM pieces;
