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

Expect both status and registry to be ok. Register and activate organizations
using [the CLI](ORGANIZATIONS.md). Restrict both HTTP entry points at your
gateway as described in [HTTP access](CONFIG.md#http-access).

## Start a run by name

The API accepts a single POST with the exact registered organization name,
seed account IDs and worker source references. Replace the placeholders in
this request template with real values. Save it in a private JSON file.
The file contains references to your data. The worker reads the data from
the configured sources using its own credentials.

```json
{
  "organization_name": "<registered name>",
  "seeds": ["<account ID>"],
  "sources": [
    {"source_id":"calls","kind":"communication","adapter":"http","resource":"<communication resource>"},
    {"source_id":"turns","kind":"transcript","adapter":"http","resource":"<transcript resource>"}
  ]
}
```

Use the resource names from the worker's `INGEST_HTTP` configuration.
For mounted exports choose `file` and the actual CSV or JSONL basename.
See [source contracts](phase1.md) for formats, optional `params` and
metadata-only ingestion. URLs and passwords belong in worker configuration.
Use `GET /api/v1/organizations` to see the active names and IDs.

```sh
API=http://127.0.0.1:3010/api/v1
curl -fsS "$API/organizations"
curl -fsS --json @run.json "$API/runs?env=test"
```

For production, send the same request to the production GSLB base URL with
`?env=prod`. One POST starts one run in one environment. A deployment pinned
to the other environment returns 403. An ambiguous active display name returns
409. Use `POST /api/v1/{organization_id}/runs` with the same body minus
`organization_name` to target an exact ID.

A successful named submission returns HTTP 202 with `organization_id`, `env`,
`run_id` and `job_id`. PostgreSQL commits the run, retention policy and first
job together. A matching worker binds the sources in that run's DuckDB
workspace before ingestion. Exact binding replays are safe on retries.
Acceptance does not guarantee the worker can reach a source. Review the job
status for failures. Repeating the creation POST creates another run.

```sh
curl -fsS "$API/$ORG_ID/runs/$RUN_ID?env=test"
curl -fsS "$API/jobs/$JOB_ID?organization_id=$ORG_ID&env=test"
```

## Reserve a run for manual source binding

For the earlier multi-step workflow, submit `seeds` and optional `params`
without `sources` to `POST /api/v1/{organization_id}/runs?env=test&defer=true`.
HTTP 201 returns a reserved ID and null job ID. Bind sources, then submit
`POST /api/v1/{organization_id}/runs/{run_id}/stages/pipeline`.
Stage calls still support `Idempotency-Key` for safe resubmission of identical work.

## Cornucopia reviewer reads

All paths below are relative to `/api/v1`. Choose a single `env` value. The UI proxy pins this parameter.

| GET path | Response |
| --- | --- |
| `/organizations` | Active organization IDs and names |
| `/{organization_id}/runs` | Newest first. Optional `prefix`, `status`, `cursor` and `limit` from 1 to 100. Pass `next_cursor` back as `cursor` |
| `/{organization_id}/runs/{run_id}/report` | Standalone HTML evidence table with embedded SVG |
| `/{organization_id}/runs/{run_id}/graph.svg` | Standalone organization chart image |
| `/{organization_id}/runs/{run_id}/vocabulary` | Pinned correction options or null |
| `/{organization_id}/runs/{run_id}/board` | Read-only findings and pending approvals. Optional `offset` and `kind` |
| `/{organization_id}/runs/{run_id}/expansion-rounds` | Temporary decisions and stop reasons |
| `/{organization_id}/runs/{run_id}/traces` | Opik trace page. Pages start at 1 |
| `/traces/{trace_id}?organization_id={organization_id}&run_id={run_id}` | Scoped root and page of child spans |

Person, flag, report and chart reads accept an optional `snapshot_id`.
Omit it for the latest published result. A missing revision returns 404.
[Download both artifacts for one revision](phase9.md#manual-review-with-real-data).
Protect downloads with the same gateway rules as transcripts.
Version changes
accept `expected_name` alongside `expected_active`. The [review guide](phase12.md)
walks through the workflow.

## Review delegated investigations

Use `GET /api/v1/{organization_id}/runs/{run_id}/investigations` on a run with
a live workspace. Optional `item_id` filters by work question and `offset` skips
rows in pages of 50. Use `POST tools/get_sources` under the same run URL with
`claim_ids` and `msg_ids` arrays to verify the report. Both routes can expose
sensitive evidence. Apply the same infrastructure access controls as for transcripts.
See the [review walkthrough](phase8-1.md#manual-review-with-real-data).

## Browse run evidence

Under `/api/v1/{organization_id}/runs/{run_id}` the following reads accept
`q` (literal case-insensitive search, up to 256 characters) and `offset`
(nonnegative, starting at zero). Each page contains up to 50 rows. Protect
request URLs in gateway logs because searches can contain private names.

- `GET /mentions` reads PostgreSQL. Use `snapshot_id` from the first response
  on later pages to keep one revision. `recorded: false` marks an older
  revision without a mention table. An empty result with `recorded: true`
  means no groups match. Each group's `account_rounds` maps IDs to input
  round 0, expansion rounds or null for contacts outside the queried batches.
- `GET /evidence/{dataset}` reads the live DuckDB workspace. The allowed
  datasets are `claims`, `raw_claims`, `findings`, `verdicts`, `work`,
  `investigations`, `people`, `entities`, `mentions`, `candidates`, `conversations`,
  `segments`, `acts`, `communities`, `edges`, `metrics`, `calls` and `tools`.
  A stage that has not produced its tables or an expired workspace can return
  404. Results can change during ongoing research. No agent tools run on read.

Use a real completed run URL in `RUN` and an existing revision UUID in `REV`.

```sh
curl -fsS "$RUN/mentions?env=test&snapshot_id=$REV"
curl -fsS "$RUN/evidence/findings?env=test&offset=0"
curl -fsSG "$RUN/evidence/claims?env=test" --data-urlencode "q=$PERSON_ID"
```
