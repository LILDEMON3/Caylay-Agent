-- Keep restart tokens in the workspace only. A new pass can inherit a
-- completed high-water mark, never an in-flight cursor from another pass.
INSERT INTO sync_state(source_id, scope, cursor, query_key)
VALUES ($source, $scope, (
    SELECT watermark FROM sync_state
    WHERE source_id = $source AND query_key = $query AND done AND watermark IS NOT NULL
    ORDER BY last_success_at DESC LIMIT 1
), $query) ON CONFLICT DO NOTHING;
