# Migration CLI

[Complete deployment guide](DEPLOYMENT.md) covers fresh external databases, both schemas, agent storage and moving hosts.

Run from the project root after `make lint` installs the locked environment.
See [local setup](RUNBOOK.md#registry-upgrade) for the PostgreSQL login and grants.

```sh
.venv/bin/python -m orgmap.app.cli.migrate --help
.venv/bin/python -m orgmap.app.cli.migrate registry history
.venv/bin/python -m orgmap.app.cli.migrate registry heads
.venv/bin/python -m orgmap.app.cli.migrate registry current
.venv/bin/python -m orgmap.app.cli.migrate registry upgrade
```

| Action | Effect |
|---|---|
| `history` | List revisions in the selected repository directory, newest first |
| `heads` | Show the latest revision IDs available in the repository |
| `current` | Read the installed revision, or print `base` for an unversioned schema |
| `revision -m "description"` | Generate one new Python migration file locally |
| `upgrade` | Apply pending revisions up to the latest head |
| `downgrade --to REVISION --confirm-downgrade` | Undo revisions newer than the given exact destination |

**Omitting the action defaults to upgrade** for compatibility. Use `current`
to inspect without applying changes. At this release an upgraded registry prints
`r0002_base (head)`. Repeating an upgrade at head has no schema effect.

## Organization databases

History, heads and revision generation work offline. Test and prod share the
same files. Each schema independently tracks its progress to `o0004_optimization`.

```sh
.venv/bin/python -m orgmap.app.cli.migrate organization history
.venv/bin/python -m orgmap.app.cli.migrate organization heads
```

For live operations, the organization must already be [registered](ORGANIZATIONS.md#register), its database
and both schemas must exist. The operator needs registry read access and a
migration login that owns the schemas. See [schema prerequisites](SCHEMA.md#2-organization-databases). Disabled routes are eligible for initialization before activation.
Supply `ORGMAP_ORGANIZATION_MIGRATOR_USER` and `ORGMAP_ORGANIZATION_MIGRATOR_PASSWORD`
via the process environment for this organization. Keep these separate from
the runtime logins and registry migrator. Set `ORG_ID` to the registered ID.

```sh
.venv/bin/python -m orgmap.app.cli.migrate organization current --id "$ORG_ID" --env test
.venv/bin/python -m orgmap.app.cli.migrate organization upgrade --id "$ORG_ID" --env test
```

Expect `o0004_optimization (head)`. Review test before updating production.

```sh
.venv/bin/python -m orgmap.app.cli.migrate organization upgrade --id "$ORG_ID" --env prod
.venv/bin/python -m orgmap.app.cli.migrate organization current --id "$ORG_ID" --env prod
```

Each invocation targets one existing schema. Provision databases, logins and
schemas manually. A failed access check rolls back the upgrade. Inspect
the role names and inherited privileges before retrying. Repeating an upgrade
at head checks access again without replaying grants for a renamed login.

## Author a revision

Choose one history. Run this only when starting a new migration.

```sh
.venv/bin/python -m orgmap.app.cli.migrate organization revision -m "Create run tables"
```

Alembic writes a file under `orgmap/dal/migrations/organization/`. Use `registry`
for registry changes. Implement both generated functions before upgrading.
They raise NotImplementedError until filled in. Keep the matching revision SQL in
`orgmap/shared/sql/postgres/migrations/{organization,registry}/`
and commit both files together. Leave previously applied revisions unchanged.

## Rollback and errors

Review each affected downgrade function and back up data first. The destination
is the revision to **keep**. Use an exact ID from the selected history.
`base` removes all applied revisions. On the registry this drops the organizations
table and its rows. The following example needs a destination in `REVISION_ID`.

```sh
.venv/bin/python -m orgmap.app.cli.migrate registry downgrade --to "$REVISION_ID" --confirm-downgrade
```

Both directions require the migration lock. If busy, wait for the other
transaction to finish before retrying. Registry reads use the runtime login.
Registry writes require the separate credentials in [configuration](CONFIG.md).
Invalid arguments exit with status 2. Execution failures return a nonzero status.
Inspect `current` after a failure before retrying.
