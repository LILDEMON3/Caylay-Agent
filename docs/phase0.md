# Phase 0 · Run and job operations

## Start the services

First follow [registry setup](RUNBOOK.md#registry-upgrade) and [manual organization
registration](ORGANIZATIONS.md). The API and worker never provision databases,
apply migrations or activate organizations. The API health check requires
SELECT access on the migrated registry. Neither the migration login nor the
bootstrap administrator belongs in a runtime container.

A local process uses the repository's optional `.env` and its inherited
environment. For Compose, put application options and the in-container path to
`PGPASSFILE` in the ignored `.env.runtime` file. Compose explicitly injects the
registry login and the internal PostgreSQL address. It does not copy the whole
bootstrap `.env` into the services. For password authentication mount the real
passfile read-only into both containers using a local Compose override. Keep
mode 0600 and ownership by the process user, UID 10001 in the image. Use database
hostnames reachable from both the registry operator and the runtime containers.
For the bundled PostgreSQL server that hostname is `postgres` on the Compose
network. Run operators on the same network when host-side DNS differs.

```sh
docker compose config --quiet
docker compose up --build -d --wait api worker
docker compose logs --tail=30 worker
curl -fsS http://127.0.0.1:8000/api/v1/health
```

Health returns `{"status":"ok","registry":"ok"}`. A 503 means the registry
check failed. Check PostgreSQL, migrations and grants. The probe does not
test every organization, the worker or external providers. OpenAPI is at
`/docs`. Bind to loopback for local review and use TLS at the deployment edge.

For a network requiring a private certificate authority, pass the approved CA
bundle to BuildKit as a temporary build secret. For example, if the host trust
store contains that CA, run the following command from the repository root.

```sh
docker build --secret id=ca_bundle,src=/etc/ssl/certs/ca-certificates.crt -t orgmap-local .
```

To run the same entry points from a locked host environment, start each in its
own terminal after `uv sync --locked`.

```sh
.venv/bin/python -m uvicorn orgmap.app.api:create_app --factory --no-access-log
.venv/bin/python -m orgmap.app.worker
```

## Enroll a client

`ORGMAP_API_KEYS_FILE` defaults to `config/api_keys.toml`. The shipped file denies
all client access. Replace the empty list with one `[[api_keys]]` section per
high-entropy client key. Each section requires the lowercase SHA-256 hexadecimal
`digest` of the exact key bytes, `organization_id` and `env` (`test` or `prod`).
Optional fields are `expires_at` (timezone-aware TOML datetime) and `revoked`
(boolean). Duplicate digests fail startup. Use a second key for the other
environment. To calculate a digest locally without placing a key in command
arguments, run the following.

```sh
python3 -c 'import getpass, hashlib; print(hashlib.sha256(getpass.getpass().encode()).hexdigest())'
```

The policy is read at startup. Redeploy both legs on rotation or revocation.
Rebuild if using the image's bundled policy. A read-only mount at the
configured path lets operators update it independently of the image. Never
commit the original key or supply it in a query string, run parameter or job
payload. A missing, revoked or expired key gives 401. An organization or
environment mismatch gives 403.

## Manual run using your own data

Set `ORG_ID` to the URL-safe ID of an active organization. Set `RUN_FILE` to
a private JSON file with a nonempty `seeds` array of real account IDs as
strings and optional `params` and `versions` objects. Keep credentials out of all
three fields. Read the key into a shell variable without echoing it. These Bash
commands send the header over standard input.

```bash
BASE=http://127.0.0.1:8000/api/v1
read -rsp 'Client key ' API_KEY
printf '\n'
orgmap_request() {
  printf 'X-API-Key: %s\n' "$API_KEY" | curl -fsS --header @- "$@"
}
orgmap_request -H 'Content-Type: application/json' --data-binary "@$RUN_FILE" \
  "$BASE/$ORG_ID/runs?env=test&defer=true"
```

Expect HTTP 201 with a new `run_id` and null `job_id`. Set `RUN_ID` from that
response. Configure required sources before running data stages. To schedule
the full pipeline during creation, use `defer=false` instead. It returns 202
and both identifiers. A deferred run remains queued without a job until a
stage is explicitly submitted.

```bash
WORK_KEY=$(python3 -c 'import uuid; print(uuid.uuid4())')
orgmap_request -X POST -H "Idempotency-Key: $WORK_KEY" \
  "$BASE/$ORG_ID/runs/$RUN_ID/stages/pipeline?env=test"
```

Expect HTTP 202. Set `JOB_ID` from the response. For a single stage replace
`pipeline` with the registered stage name. The isolated Phase 0 wiring has
`check_run`, which verifies the scoped run using the worker's database login.
The integrated pipeline runs the installed stages in registration order and
excludes manual optimization. A full run with live providers can incur costs.

```bash
orgmap_request "$BASE/jobs/$JOB_ID"
orgmap_request "$BASE/$ORG_ID/runs/$RUN_ID?env=test"
unset API_KEY
```

The job lookup uses the key's organization and environment. The run lookup
includes original seeds, parameters, pinned version values, job statuses and
stage progress. Successful jobs show `succeeded` and a terminal run shows
`completed`. Failures expose a short error class. The API never returns the
worker token. Reusing a stage key with the same options reuses the job.
A different payload with that key gives 409. A new key requests fresh work
and can reopen a completed or failed run. Active work on the run gives 409.
Run creation itself allocates a fresh UUID on every request.

## Why interrupted work can resume

* The route is resolved from an active registry record on each transaction.
  The login selects the environment, and transaction-local `search_path`
  plus database privileges isolate schemas. The two schemas share Alembic
  files but advance independently. See [migration commands](MIGRATIONS.md).
* `job_claim.sql` uses `FOR UPDATE OF j, r SKIP LOCKED` to let another
  worker take a different job without waiting. A short transaction increments
  attempts, rotates a random token and advances the run owner's generation.
  The claim commits before any network call. Each run permits one active job.
* `job_fence.sql` checks both ownership records using database time. A final
  `FOR SHARE` lock holds the result stable until the scoped transaction commits.
  An expired token rolls back the write. The heartbeat thread renews both
  leases every third of the configured TTL. Reserve pool capacity for that
  thread and keep transactions short.
* The initial job snapshots the ordered stage names. A successful stage writes
  a checkpoint keyed by run, job and stage. A reclaimed job skips those stages.
  A crash after publishing but before the checkpoint can repeat a stage.
  Handlers must tolerate replay, including duplicate external calls. A lease
  cannot undo an external request or fence a separate file by itself. All
  workers must share persistent run storage with reliable cross-host locking.
  New threads created by a stage must propagate the worker's context variables
  for the PostgreSQL fence to apply.
* `SIGTERM` stops new claims and permits current work to finish. A forced stop
  leaves a recoverable lease. After expiry another worker can claim the job.
  A crash on the last attempt is recorded as `LeaseExpired` on a subsequent
  poll. Normal handler exceptions retry with capped exponential delays.
  Job changes send a PostgreSQL notification on `orgmap_jobs` containing only
  the schema. Workers poll for correctness even if notifications are missed.

## Process controls

| Setting | Default | Effect |
|---|---|---|
| `ORGMAP_WORKER__ENV` | test | One environment per worker deployment. Deploy a separate worker for production. |
| `ORGMAP_WORKER__POLL_S` | 2 | Delay after an idle sweep |
| `ORGMAP_WORKER__LEASE_S` | 90 | Job and run lease lifetime |
| `ORGMAP_WORKER__MAX_ATTEMPTS` | 4 | Total attempts, copied at submission, including the first |
| `ORGMAP_WORKER__RETRY_BASE_S` | 5 | Delay after the first exception |
| `ORGMAP_WORKER__RETRY_CAP_S` | 300 | Upper bound on each retry delay |
| `ORGMAP_TRACING__PROVIDER` | disabled | Set to `opik` for explicit export |
| `ORGMAP_TRACING__URL` | unset | Required self-hosted Opik API URL when enabled |
| `ORGMAP_TRACING__PROJECT` | orgmap | Opik project |
| `HTTP_PORT` | 8000 | Host-side Compose port |

Opik runs externally. The Python SDK creates a root job trace and nested
stage spans with scoped metadata. Look up the job's `trace_id` in the selected
Opik project. The exporter sends operation names, scoped identifiers and
outcomes. It does not capture handler inputs or exception messages. No trace
ID is expected with the disabled exporter. A trace ID alone does not confirm
delivery. Inspect SDK errors and verify the trace in Opik. Logs use the job
ID, stage and run ID for correlation even with tracing disabled.
