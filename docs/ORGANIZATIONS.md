# Manual organization registration

[Complete deployment guide](DEPLOYMENT.md) covers fresh external databases, both schemas, agent storage and moving hosts.

Run from the project root. [Upgrade the registry](RUNBOOK.md#registry-upgrade)
and manually [provision the organization database](SCHEMA.md#2-organization-databases)
with both schemas and separate runtime logins. Use one canonical hostname.
Different DNS names can point at the same database and defeat endpoint comparison.

## Inspect

```sh
.venv/bin/python -m orgmap.app.cli.organizations --help
.venv/bin/python -m orgmap.app.cli.organizations list
```

Expect one JSON object per organization, including its status, database address
and login names. An empty registry prints no lines and exits successfully.
Both `list` and `check` use the read-only registry login. Writes require the
[registry operator login](CONFIG.md#registry-migration-login).

## Register

Set the shell variables below to the real organization details. Use the port
reachable from the CLI and runtime. Omitting `--port` uses 5432.

```sh
.venv/bin/python -m orgmap.app.cli.organizations register \
  --id "$ORG_ID" --name "$ORG_NAME" --host "$DB_HOST" --port "$DB_PORT" \
  --database "$DB_NAME" --test-user "$TEST_USER" --prod-user "$PROD_USER"
```

Expect `Organization status: disabled`. Reusing an ID or database endpoint
fails and leaves the existing route intact. Registration only inserts metadata.
Run the [organization migrations](MIGRATIONS.md#organization-databases) for
test and prod before enabling the route.

## Activate and verify

Configure [runtime login credentials](CONFIG.md#organization-runtime-logins)
for both environments in the operator process and on each deployment leg.

```sh
.venv/bin/python -m orgmap.app.cli.organizations enable --id "$ORG_ID"
.venv/bin/python -m orgmap.app.cli.organizations check --id "$ORG_ID" --env test
.venv/bin/python -m orgmap.app.cli.organizations check --id "$ORG_ID" --env prod
```

Activation locks the registry row and opens each schema as its runtime login.
It checks database, user, schema, effective schema privileges and the Alembic
head. Failure leaves the previous status unchanged. Success prints
`Organization status: active`. Each check then uses the normal runtime path
and prints the environment and installed revision, currently `o0004_optimization`.
These checks do not exercise every table privilege. Coordinate migrations
separately since the registry lock covers only the organization record.

## Disable

```sh
.venv/bin/python -m orgmap.app.cli.organizations disable --id "$ORG_ID"
```

Expect `Organization status: disabled`. This works even during an organization
database outage. Each new runtime lookup reads the shared registry. Once
the change commits, subsequent lookups fail on both legs. Work that already
passed lookup can finish. Disabling preserves all runs and migration access.

Use `open_runtime_databases(settings)` once per process. It opens pools on demand
and retains them until shutdown. Size PostgreSQL for the sum across active
logins, processes and both legs. If the registry is unavailable, new lookups
fail even for pooled connections. Restart processes to release idle pools
for retired routes.

## Compare two real organizations

After enabling both, use the actual IDs to inspect the four runtime routes.

```sh
.venv/bin/python -m orgmap.app.cli.isolation "$FIRST_ORG_ID" "$SECOND_ORG_ID"
```

Expect four lines with ID, schema, database, login and revision. The command
checks separate endpoints and effective schema privileges using real runtime
connections. A nonzero exit indicates a failure. It cannot identify DNS aliases,
verify all possible inherited role switches, or replace reviewing CONNECT grants.
