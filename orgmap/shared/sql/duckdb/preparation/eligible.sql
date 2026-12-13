-- Retain original indices even when other turns are filtered.
CREATE TEMP TABLE segment_filter AS
SELECT conversation_id, segment_index,
       NOT ($skip_empty AND regexp_full_match(text, '\s*'))
       AND NOT list_contains($noise::VARCHAR[], lower(trim(text))) AS keep
FROM transcript_segments;
