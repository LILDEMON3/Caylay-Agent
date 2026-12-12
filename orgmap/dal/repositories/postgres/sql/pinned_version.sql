SELECT v.* FROM runs r JOIN versions v ON v.version_id=CAST(r.versions ->> :key AS uuid)
WHERE r.run_id=:run_id
