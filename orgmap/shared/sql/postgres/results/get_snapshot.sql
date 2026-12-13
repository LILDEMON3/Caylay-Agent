SELECT inputs, tree, cards, flags, method_params
FROM tree_snapshots
WHERE run_id = :run_id
  AND (CAST(:snapshot_id AS uuid) IS NULL OR snapshot_id = :snapshot_id)
ORDER BY ordinal DESC LIMIT 1
