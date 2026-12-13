# Phase 1 · Canonical data and ingestion

## Decisions on 2026-12-12

1. The source, sync and browse ports in `dal/interfaces/ingestion.py` use the same run-local workspace. Ingest and prepare are temporary stages. Their rows expire with the run volume, including source bindings and original responses. Retain original exports separately for replay. The source address and credential are operator settings. Clients register a reference only.
2. The DuckDB schema and named statements live under `dal/repositories/duckdb/ingestion/`. A single transaction stores a page, its canonical rows and the next cursor. `advance.sql` matches the previous cursor so that a stale worker cannot overwrite a newer position. The batch hash includes the account list, source and plan. Retrying the same key skips completed batches. A new key can inherit a completed watermark for precisely the same accounts and window. Repeating a page cannot add duplicate conversations, endpoint usage or transcript segments.
3. The first valid observation fixes A and B for one conversation. Reversed observations must swap accounts and endpoints together. In `conflicts.sql`, incoming and outgoing are already resolved to an actual account. Disagreement leaves the starter unknown and flags all observations. Account and timing disagreements instead fail the page. A full account means its batch reached the terminal page, even if zero conversations matched. `endpoints.sql` treats touching intervals as separate and detects concurrent use by different accounts.
4. The worker drains a run-local table of transcript jobs within the background sync. Queue leases stay in PostgreSQL. No database lock spans HTTP. Each successful job commits the raw response, ordered segments and completion together. Missing transcripts leave the sync unfinished. Retrying with the same key continues with pending jobs. Jobs are processed sequentially. Already received transcripts are immutable within a run.
5. Extend a source by implementing the small reader or normaliser protocol and registering a class in `app/ingestion.py`. A source-specific normaliser is necessary when returned speaker labels follow another orientation. The generic reader assumes that A and B follow the first accepted observation.

## Operator settings and contracts

Set the following in the process environment, separate from the main dotenv file. Only workers require the mount or credentials.

| Variable | Default | Purpose |
|---|---|---|
| INGEST_ROOT | unset | Absolute read-only data mount, independent of workspace storage |
| INGEST_HTTP | empty object | JSON indexed first by exact organization ID, then environment, kind and resource. Each leaf contains an HTTPS `url` and optional `bearer`. Use a secret manager. |
| INGEST_PAGE_SIZE | 250 | Requested communication page size and transcript queue read size, maximum 1000 |
| INGEST_REQUESTS_PER_SECOND | 2 | Limit per HTTP reader. Separate workers have independent rates. |
| INGEST_TIMEOUT_S | 30 | HTTP timeout per network operation |
| INGEST_ATTEMPTS | 4 | Total attempts including the first |
| INGEST_MAX_BACKOFF_S | 60 | Random exponential delay cap. Numeric Retry-After can require a longer pause. |
| INGEST_MAX_RESPONSE_BYTES | 16777216 | HTTP body limit and CSV field limit |

The worker resolves files beneath `$INGEST_ROOT/<sha256 of UTF-8 organization ID>/<env>/`. Use simple filenames ending in `.csv` or `.jsonl`, without symlinks. Supply one communication file and one transcript file. Use UTF-8. CSV requires a header. JSONL requires one object per line.

- Communication fields are `conversation_id`, `account_a`, `account_b`, optional `endpoint_a` and `endpoint_b`, `direction` (incoming or outgoing), `started_at` and `ended_at` with explicit offsets. Use strings for IDs. Side A is the queried account. Export both observations where applicable. File pages store the selected source records re-encoded as JSON. Never reorder or truncate a file used for incremental sync. Start a fresh run for replacements.
- Transcript fields are `conversation_id` and `transcript`. Supply a full transcript per record. JSON turns accept `text`, optional `speaker_side` or `speaker`, optional `speaker_account` and `start_offset_s`. CSV may carry compact JSON in its quoted transcript field. A line beginning with A, B, 1 or 2 and a colon identifies that side. Plain sentences get unknown speakers. Segment IDs append a colon and zero-based index. Each message lookup uses this entire ID.
- HTTP uses POST with JSON. Communication requests include `account_ids`, `cursor`, `limit`, `window_start` and `window_end`. Expect a JSON object containing `rows` as above and optional `next_cursor`. A missing or null next cursor ends the batch. Optionally return `watermark` on the final page for the next incremental pass. Use non-secret cursors because status exposes them. Transcript requests contain `conversation_id`. Responses may be plain text, a JSON list, or an object containing `transcript`, `segments`, `turns` or `text`. Successful HTTP response bodies are retained as UTF-8 text. A provider with different methods or field names needs its own registered reader.

Run parameters include `batch_size` (50), `max_endpoint_users` (4, above which an endpoint is shared), `fetch_policy` (full, or none for metadata only), optional inclusive `window_start` and exclusive `window_end` applied to the conversation start, and `sync_key` (initial). Expansion passes supply a positive `round` and the new `expansion` account list. The original `seeds` stay fixed.

## Manual check with your exports

Create a run first. Set API, ORG, RUN and KEY, plus the basenames COMM_FILE and TEXT_FILE from the worker mount. Use a URL-encoded organization ID. These commands assume the default test environment.

```sh
BASE="$API/api/v1/$ORG/runs/$RUN"
curl -fsS -H "X-API-Key: $KEY" -H 'Content-Type: application/json' \
  -d "{\"source_id\":\"calls\",\"kind\":\"communication\",\"adapter\":\"file\",\"resource\":\"$COMM_FILE\"}" "$BASE/sources"
curl -fsS -H "X-API-Key: $KEY" -H 'Content-Type: application/json' \
  -d "{\"source_id\":\"turns\",\"kind\":\"transcript\",\"adapter\":\"file\",\"resource\":\"$TEXT_FILE\"}" "$BASE/sources"
curl -fsS -H "X-API-Key: $KEY" "$BASE/sources"
curl -fsS -X POST -H "X-API-Key: $KEY" "$BASE/sync"
curl -fsS -H "X-API-Key: $KEY" "$BASE/sync/status"
curl -fsS -H "X-API-Key: $KEY" "$BASE/query-batches"
curl -fsS -H "X-API-Key: $KEY" "$BASE/accounts?limit=50&offset=0"
curl -fsS -H "X-API-Key: $KEY" "$BASE/sessions/$CONVERSATION_ID"
curl -fsS -H "X-API-Key: $KEY" "$BASE/messages/$CONVERSATION_ID:0?radius=3"
```

Expect two bindings and a job receipt. After completion, compare counts to distinct conversations in the window and check a URL-encoded conversation ID from your data. Compare its first four segments against the source. Repeat sync and confirm counts remain stable. For recovery, interrupt the worker on a test run after a page completes. Once its lease is reclaimed, the cursor should continue from the last committed page. Errors on malformed rows require correcting the export or adapter. No real provider, export, failover or throughput has been validated in this checkout.

The API defers processing by default. Bind sources before requesting
`POST .../stages/pipeline`. Supply a new `?sync_key=` value on `POST .../sync`
to start an incremental pass. The optional Idempotency-Key header applies to
the submission itself. A fresh header with the original sync key resumes
previous cursors after a failed job.
