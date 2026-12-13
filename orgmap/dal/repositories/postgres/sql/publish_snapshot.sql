INSERT INTO tree_snapshots (snapshot_id, run_id, inputs, tree, cards, flags, method_params)
SELECT :snapshot_id, :run_id, CAST(:inputs AS jsonb), CAST(:tree AS jsonb),
       CAST(:cards AS jsonb), CAST(:flags AS jsonb), CAST(:method_params AS jsonb)
WHERE (SELECT snapshot_id FROM tree_snapshots WHERE run_id = :run_id ORDER BY ordinal DESC LIMIT 1)
  IS NOT DISTINCT FROM CAST(:expected AS uuid)
RETURNING snapshot_id
