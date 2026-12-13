# Phase 7 · Research tools and coverage

## Decisions recorded 2026-12-12

1. One work queue lives inside the fenced run workspace. A single transaction claims only rows in the earliest active round. The minimum includes leases, so a slow worker prevents the next round from jumping ahead. A new claim reopens expired leases. The original input, mentioned people, shadows and the configurable contact boundary all enter the membership round. The structure round uses accepted membership verdicts. Repeated population preserves closed and unresolved questions. Assembly may insert independent conflict items.
2. The temporary storage choice changes the SQL and board implementation. Seven fixed DuckDB views replace arbitrary SQL on a PostgreSQL role. The input selects a reviewed statement by exact normalized text. No user SQL reaches the driver. A separate read-only connection, an interrupt timer and a 501-row probe enforce the database boundary, timeout and truncation indicator. Writers commit the audit digest separately even after a rejected submission. Workers poll findings under the workspace lock. PostgreSQL job leases coordinate deployments. There is no cross-volume DuckDB lock, LISTEN/NOTIFY or SKIP LOCKED within a run.
3. The source segment is authoritative. The evidence gate reuses the verification aligner before any verdict or entity mutation. It returns all failed citation indices and message IDs. The store saves the source slice, offsets and match type. Membership, unit, function, level and topic require catalog IDs. Reporting requires a different existing person. Names are open vocabulary. The checker drains pending verdicts during the research stage, can lower confidence and flags unsupported decisions. The assembly stage sees accepted rows only.
4. For manager contests, each surviving argument contributes validity times grounding times one minus the product of rebuttal validity and grounding. A strong rebuttal zeros it. Similar opposing arguments cancel. Pairwise wins contribute separately. High confidence requires explicit or act evidence. The service records the full contest and leaves the item claimed if the verdict conflicts with the winner or there is no winner. A single low-confidence candidate needs further evidence or an unresolved decision. Agent proposals never fetch data.
5. Search uses substring and trigram overlap over eligible segments. A scan may be expensive for a large workspace. Identity evidence comes from the entity stage. The service does not invent match probabilities when no probabilistic model is configured.

## Configuration

Use the prefix `ORGMAP_RESEARCH_`. Defaults are `BOUNDARY=3` conversations, `LEASE_SECONDS=1800`, `SQL_TIMEOUT=15` seconds, `FUZZY=90`, `TRIGRAM=0.65`, `CONTEST_MARGIN=0.2` relative support, `REBUTTAL_THRESHOLD=0.8`, `SIMILARITY_THRESHOLD=0.9`, `ARGUMENT_WEIGHT=1` and `PAIR_WEIGHT=1`. These choices require calibration on reviewed transcripts.

[Phase 8.1](phase8-1.md) adds original source lookup and an investigation history. The critique now sees only the subject, question, proposed value and evidence.

## HTTP inspection

Start with a run through entity resolution. Set RUN to its full API path including /api/v1, organization and /runs/{run_id}. The commands use the test environment. Append ?env=prod to the URL only for an authorized production inspection.

```sh
curl -fsS "$RUN/tools"
curl -fsS "$RUN/findings"
curl -fsS "$RUN/tools/sql_query" --json '{"sql":"SELECT * FROM v_observation"}'
curl -fsS "$RUN/tools/claim_items" --json '{"n":1}'
curl -fsS "$RUN/tools/get_dossier" --json "$PERSON_JSON"
curl -i "$RUN/tools/submit_verdict" --json "$VERDICT_JSON"
curl -fsS "$RUN/tools/release_item" --json "$ITEM_JSON"
```

GET tools returns the entire tool catalog with input and output schemas. POST tools/{tool_name} accepts its JSON input. GET findings accepts person_id, kind and offset. Expect coverage rows and a truncation flag, then the earliest open items. Use the returned person_id for PERSON_JSON. Set VERDICT_JSON from the published schema with real evidence. Alter a quote substantially to check for HTTP 422. The item stays leased on rejection. Use the same gateway reviewer identity to release it with ITEM_JSON containing the item_id. A successful submission closes it unless contested, so skip release in that case. A successful manual claim changes the live queue.
