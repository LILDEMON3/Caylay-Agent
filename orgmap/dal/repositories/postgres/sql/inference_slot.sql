-- LIMIT stops evaluation after the first successful session lock.
SELECT slot FROM generate_series(1, %s) AS slot
WHERE pg_try_advisory_lock(%s, slot) LIMIT 1;
