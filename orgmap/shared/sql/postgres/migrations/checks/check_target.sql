-- Fail if PostgreSQL skipped a missing schema or the connection targets a different database.
SELECT pg_catalog.current_database() = :database AND pg_catalog.current_schema() = :schema
