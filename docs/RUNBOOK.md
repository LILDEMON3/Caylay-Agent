# Local PostgreSQL

[Complete deployment guide](DEPLOYMENT.md) covers fresh external databases, both schemas, agent storage and moving hosts.

Run commands from the project root. Compose starts PostgreSQL alone. The API and
worker come later. Run registry upgrades separately. This workspace already has a local .env file.

## First start on a new machine

Use Docker Compose v2, Python 3.12, uv and Make. Generate separate local
passwords only if .env does not exist. The following command refuses to
overwrite an existing file.

```sh
(umask 077; set -C; python3 -c 'import secrets; print("POSTGRES_PASSWORD=" + secrets.token_hex(32)); print("ORGMAP_REGISTRY_PASSWORD=" + secrets.token_hex(32))' > .env)
```

For an existing .env, supply both passwords through the environment or the
ignored local file. Keep that file private. Avoid printing expanded Compose
configuration or sharing container metadata, which may contain credentials.

```sh
make lint
docker compose config --quiet
docker compose up -d --wait postgres
docker compose ps
```

Expect a healthy PostgreSQL 16 service on loopback. The health check logs in
over TCP with the registry role. The named volume persists across restarts.
On first initialization the official image creates the registry database and
runs orgmap/shared/sql/postgres/bootstrap/local-registry.sql to create a limited login. The administrator remains
separate. Bootstrap runs only on an empty volume. Changing passwords in .env
alone does not rotate database credentials on an existing volume.

## Registry upgrade

See the [migration CLI guide](MIGRATIONS.md) for inspection, revision creation and rollback.

The current workspace has already completed the one-time setup. To apply
pending registry revisions from the project root, run

```sh
.venv/bin/python -m orgmap.app.cli.migrate registry upgrade
```

Expect `r0002_base (head)` at this release. A second run reports the
same revision. No organization database is created. To check the application
login's permissions on the local instance, run

```sh
docker compose exec -T postgres sh -c 'psql -X -U "$ORGMAP_REGISTRY_USER" -d "$POSTGRES_DB"' <<'SQL'
SELECT current_user, version_num FROM public.alembic_version;
SELECT count(*) FROM public.organizations;
SELECT privilege, has_table_privilege(current_user,'public.organizations',privilege)
FROM unnest(ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE']) AS privilege;
SQL
```

Only SELECT should be true. An empty registry has zero rows.

### One-time setup for a fresh local cluster

After Compose is healthy and before the first upgrade, create the dedicated
operator login and reader role. This also works on an existing Step 0.5
volume. Skip the password generation if you already have .env.migrate.
Run the second command only for previously unconfigured clusters, using
the trusted, locally generated file. These commands require a POSIX shell.

```sh
(umask 077; set -C; python3 -c 'import secrets; print("ORGMAP_MIGRATOR_USER=orgmap_migrator"); print("ORGMAP_MIGRATOR_PASSWORD=" + secrets.token_hex(32))' > .env.migrate)
(
  set -a
  . ./.env.migrate
  set +a
  docker compose exec -T -e ORGMAP_MIGRATOR_USER -e ORGMAP_MIGRATOR_PASSWORD postgres \
    sh -c 'psql -X -U postgres -d "$POSTGRES_DB"' < orgmap/shared/sql/postgres/bootstrap/local-migrator.sql
)
```

Now run the registry upgrade command above. Keep .env.migrate private and
outside version control. For managed PostgreSQL, have the database operator
provision equivalent roles and privileges. Limit registry writer credentials to
migration jobs and [manual registration commands](ORGANIZATIONS.md). The PostgreSQL 16 membership explicitly grants the
runtime login inheritance of orgmap_registry_reader privileges.

## Review the application connection

```sh
.venv/bin/python - <<'PY'
from sqlalchemy import text
from orgmap.app.container import open_databases
from orgmap.shared.config import load_settings

with open_databases(load_settings()) as db:
    with db.registry() as connection:
        print(connection.execute(text("SELECT current_database(), current_user, current_schema()")).one())
        print(connection.scalar(text("SHOW search_path")))
PY
```

With the defaults expect `('orgmap_registry', 'orgmap', 'public')` and
`public, pg_temp`. The registry contains organization routing metadata after its first upgrade.

To inspect rollback manually, run the following read-only exercise.

```sh
.venv/bin/python - <<'PY'
from sqlalchemy import text
from sqlalchemy.exc import DataError
from orgmap.app.container import open_databases
from orgmap.shared.config import load_settings

with open_databases(load_settings()) as db:
    try:
        with db.registry() as connection:
            print(connection.scalar(text("SELECT pg_backend_pid()")))
            connection.execute(text("SELECT 1/0"))
    except DataError as error:
        print(error.orig)
    with db.registry() as connection:
        print(connection.scalar(text("SELECT pg_backend_pid()")))
PY
```

Expect a deliberate division-by-zero error between two process IDs. In an idle
single-client pool both IDs should match. Rollback makes that session reusable.

## Operations

- Stop with `docker compose stop postgres`. Restart with `docker compose up -d --wait postgres`.
- If port 5432 is occupied, set ORGMAP_REGISTRY_PORT in .env and recreate the
  service. This changes the host port only.
- For startup failures inspect `docker compose logs --tail=40 postgres` locally.
  Check that .env matches the original credentials and the SQL mount is readable.
- Preserve the volume when troubleshooting. Removing it destroys the database.
- In OpenShift, use the managed PostgreSQL endpoint. Local Compose initialization
  is for development. Provision distinct databases and restrict each runtime
  role to its own schema. Use a canonical hostname per database because aliases
  cannot be detected from URL comparison alone.

## Inspect the pool limit

To observe overflow without changing .env, run this in an idle local environment.

```sh
ORGMAP_POOL_SIZE=1 ORGMAP_POOL_MAX_OVERFLOW=1 .venv/bin/python - <<'PY'
from sqlalchemy import text
from orgmap.app.container import open_databases
from orgmap.shared.config import load_settings

with open_databases(load_settings()) as db:
    with db.registry() as first, db.registry() as second:
        for connection in (first, second):
            print(connection.scalar(text("SELECT pg_backend_pid()")))
PY
```

Expect two different PostgreSQL process IDs. The override lasts for this
command only. Restart long-lived processes after editing cached SQL files.

## Inspect migration history

Run from the project root with the local registry online. This only reads state.

```sh
.venv/bin/python - <<'PY'
from alembic.script import ScriptDirectory
from sqlalchemy import inspect
from orgmap.app.container import open_databases
from orgmap.dal.migrations.constants import HISTORIES
from orgmap.dal.migrations.runner import migration_config, show_current
from orgmap.shared.config import load_settings

for schema, directory in HISTORIES.items():
    scripts = ScriptDirectory.from_config(migration_config(schema))
    print(schema, directory.name, scripts.get_heads())
with open_databases(load_settings()) as db:
    with db.registry() as connection:
        show_current(connection, "public")
        print("Registry tables", inspect(connection).get_table_names(schema="public"))
PY
```

Expect registry head `r0002_base` and organization head `o0004_optimization`
for test and prod. Only the registry is inspected live here. For live
organization commands see the [CLI guide](MIGRATIONS.md#organization-databases).
