UPDATE sync_state SET cursor = $after, last_success_at = now(),
                      error = NULL, done = $done, watermark = $watermark
WHERE source_id = $source AND scope = $scope AND NOT done
    AND cursor IS NOT DISTINCT FROM $before
RETURNING scope;
