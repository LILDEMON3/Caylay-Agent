UPDATE optimization_runs SET calls=calls+1
WHERE opt_id=:opt_id AND run_id=:run_id AND calls<max_calls
  AND record ->> 'decision'='running'
  AND started_at + seconds*interval '1 second' > clock_timestamp()
RETURNING calls
