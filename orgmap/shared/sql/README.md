Tier: Shared · SQL resources

The DAL binds values and handles connections. All application-owned SQL lives here.
Use `constants.py` for package-relative paths.

- `duckdb/<stage>/` contains run-local operations. Named ingestion statements
  share `ingestion/operations.sql`. Graph analysis and edge storage have separate folders.
- `postgres/<feature>/` contains registry routing, jobs, run lifecycle, inference,
  checkpoints, edges, results, feedback and optimization.
- `postgres/migrations/` contains checks and immutable revision SQL. The matching
  Alembic Python revisions still live under `orgmap/dal/migrations/`.
- `postgres/bootstrap/` contains local Compose setup and the one-time external database scripts described in the [deployment guide](../../../docs/DEPLOYMENT.md).

The agent's SQL tool maps reviewed input strings to fixed DuckDB statements. It
never executes model-supplied SQL.
