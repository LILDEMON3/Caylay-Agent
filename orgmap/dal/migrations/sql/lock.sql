-- The lock is database-local. Both legs must use the same key.
SELECT pg_catalog.pg_try_advisory_xact_lock(:lock_key)
