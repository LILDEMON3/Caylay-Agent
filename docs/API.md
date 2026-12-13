# Backend HTTP review

Start the registry and apply [the registry revision](MIGRATIONS.md), then start
the API with `.venv/bin/python -m uvicorn orgmap.app.api:create_app --factory --port 3010 --no-access-log`.
The default OpenAPI explorer is at /docs. The corresponding worker command is
`.venv/bin/python -m orgmap.app.worker`. The two processes must see the same registry
and mounted run directory. Configure the worker environment separately for prod.

```sh
API=http://127.0.0.1:3010/api/v1
curl -fsS "$API/health"
```

Expect both status and registry to be ok. Register real organizations
using [the CLI](ORGANIZATIONS.md) and configure a reviewed key digest.
The organization and environment must match the key. For prod add ?env=prod
to run URLs. Keep keys outside your shell history.

```sh
curl -fsS -H "X-API-Key: $KEY" "$API/$ORG_ID/runs?defer=true" --json "@$RUN_REQUEST_FILE"
RUN="$API/$ORG_ID/runs/$RUN_ID"
curl -fsS -H "X-API-Key: $KEY" "$RUN"
curl -fsS -H "X-API-Key: $KEY" -X POST "$RUN/stages/check_run"
curl -fsS -H "X-API-Key: $KEY" "$API/jobs/$JOB_ID"
```

Use your own JSON request file with a nonempty list of account IDs under
`seeds` and optional `params`. Set RUN_ID from the creation response, then
JOB_ID from stage submission. A job progresses from queued to running to
succeeded, or reports retry_wait and eventually failed. Stage submission
supports the Idempotency-Key header. Replaying the same request and key
returns its existing job ID. New work requires a fresh key.
