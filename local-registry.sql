-- Local Compose bootstrap only. The application never needs administrator credentials.
\getenv app_user ORGMAP_REGISTRY_USER
\getenv app_password ORGMAP_REGISTRY_PASSWORD
\getenv registry_db POSTGRES_DB

CREATE ROLE :"app_user" LOGIN PASSWORD :'app_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
REVOKE ALL ON DATABASE :"registry_db" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"registry_db" TO :"app_user";
GRANT USAGE ON SCHEMA public TO :"app_user";
