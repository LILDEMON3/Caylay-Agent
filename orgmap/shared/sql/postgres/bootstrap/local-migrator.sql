-- Run once per local Compose installation, including existing Step 0.5 volumes.
\set ON_ERROR_STOP on
\getenv registry_db POSTGRES_DB
\getenv app_user ORGMAP_REGISTRY_USER
\getenv migration_user ORGMAP_MIGRATOR_USER
\getenv migration_password ORGMAP_MIGRATOR_PASSWORD

BEGIN;
CREATE ROLE :"migration_user" LOGIN PASSWORD :'migration_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
GRANT CONNECT ON DATABASE :"registry_db" TO :"migration_user";
GRANT USAGE, CREATE ON SCHEMA public TO :"migration_user";

-- The application login is NOINHERIT. PostgreSQL 16 supports per-grant inheritance.
CREATE ROLE orgmap_registry_reader NOLOGIN;
GRANT orgmap_registry_reader TO :"app_user" WITH INHERIT TRUE, SET FALSE;
COMMIT;
