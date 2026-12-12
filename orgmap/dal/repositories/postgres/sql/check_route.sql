-- PostgreSQL silently skips schemas that are missing or inaccessible.
SELECT pg_catalog.current_database() = :database
   AND pg_catalog.current_schema() = :schema
   AND current_user = :login
