-- Restrict to one run and revision before expanding the saved mention groups.
WITH chosen AS (
    SELECT snapshot_id, nullif(inputs->'mentions','null'::jsonb) AS groups
    FROM tree_snapshots WHERE run_id = :run_id
      AND (CAST(:snapshot_id AS uuid) IS NULL OR snapshot_id = :snapshot_id)
    ORDER BY ordinal DESC LIMIT 1
)
SELECT snapshot_id, groups IS NOT NULL AS recorded,
       coalesce((SELECT jsonb_agg(item ORDER BY ord) FROM (
           SELECT item, ord FROM jsonb_array_elements(groups) WITH ORDINALITY refs(item, ord)
           WHERE :term = '' OR strpos(lower(CAST(item AS text)), lower(:term)) > 0
           ORDER BY ord LIMIT :page_limit OFFSET :page_offset
       ) page), '[]'::jsonb) AS rows
FROM chosen;
