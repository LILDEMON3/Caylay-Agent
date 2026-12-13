# Cornucopia

[Deploy or migrate Cornucopia, create PostgreSQL tables and inspect results](docs/DEPLOYMENT.md) · [Review mentions and claims](docs/phase12.md#evidence-and-mentions)

[Start the React review console](docs/phase12.md) or [view the console screenshot](docs/images/cornucopia.png). The Python package and CLI continue to use `orgmap`.

[Submit a run in one POST](docs/API.md#start-a-run-by-name) · [External PostgreSQL and cleanup](docs/CONFIG.md#external-postgresql-and-openshift-cleanup)

[Configure Gemma, delegate investigations and review summaries](docs/phase8-1.md)

[Download the evidence report and chart](docs/phase9.md) · [Agent configuration](orgmap/shared/agent_config/README.md) · [SQL directory](orgmap/shared/sql/README.md)

Phase 0 includes the package layout, [settings](docs/CONFIG.md), logging,
storage interfaces and a local PostgreSQL registry. See the
[runbook](docs/RUNBOOK.md) to start the database and inspect a pooled connection.
See the [API and worker guide](docs/API.md) for execution and health checks.

See the [migration CLI](docs/MIGRATIONS.md) to inspect, create, apply or roll back revisions.

See the [organization CLI](docs/ORGANIZATIONS.md) to register, verify or disable database routes.

## Review the scaffold

From the project root with Python 3.12, uv and Make installed, run

```sh
make lint
```

The first run installs the locked development tools into a local virtual environment.
Make defaults the uv cache to this directory's ignored `.uv-cache/` for read-only
home directories. Set `UV_CACHE_DIR` to reuse an existing cache.

Start with [the architecture](docs/ARCHITECTURE.md), then review
`.importlinter`, `pyproject.toml` and `Makefile`. Package initializers contain
only tier labels. The generated `uv.lock` records exact transitive dependencies.

See the [phase log](docs/PHASE_LOG.md) and [decision history](docs/DECISIONS.md).
