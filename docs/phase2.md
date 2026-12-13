# Phase 2 · Preparing conversations

## Decisions on 2026-12-12

1. Reserve a run with `?defer=true` before binding its Phase 1 sources. Its durable seed list stays in the run snapshot. The first preparation publishes `seed_sets` and `seeds` in the run's DuckDB workspace. A later round inserts its new accounts without changing the original seeds. The research stage records decisions in `expansion_rounds`. Workspace expiration removes temporary data.
2. In `dal/repositories/duckdb/preparation/meta.sql`, a left join preserves conversations without transcripts. `n_segments` counts original turns. `n_eligible` counts turns passing the text filter. `eligible` also checks duration and the UTC cutoff day. Weekdays use ISO numbering, Monday 1 through Sunday 7. A direction conflict produces a null starter.
3. In `order.sql`, `row_number() over (order by started_at, conversation_id)` numbers eligible calls from 1, oldest first. The second key makes simultaneous starts reproducible. Date batches use UTC. `render.sql` reads bounded ranges of these positions. The worker commits all ranges and the pair index together, so a failed rebuild leaves the previous queue intact.
4. The one-line JSON header identifies the conversation, UTC timestamp, duration, starter and account aliases A and B. Each message is a separate line containing its tag, speaker alias and a JSON-quoted string. Unknown speakers and starters use a question mark. A tag consists of the letter m followed by the original segment index plus one. Filtering preserves gaps. Resolve short tags only through that conversation's `tags` dictionary. Identical inputs keep the same IDs and text. A and B follow the stored orientation of each call. Check the next header when reading across a pair.
5. The pair ID hashes the JSON array of sorted account IDs. This preserves a single reading order for both directions and avoids delimiter collisions. `pair_timelines` indexes only eligible conversations in the run window. Each extraction sees one conversation. A researcher can instead read a pair over time. The prefix sum in `pair_slice.sql` locates the requested character range without collecting the entire timeline in Python. Each page fits the requested UTF-8 byte budget, conservative for byte-fallback tokenizers. This is an estimate. The service prefers complete lines, but a very long line can span pages. Continue with `next_offset` until null. Keep the same accounts, window and prepared snapshot while paging.

## Run parameters

| Name | Default | Meaning |
|---|---|---|
| cutoff_date | absent | Last inclusive UTC date eligible for extraction. This limits the queue, not the source data used by graph analytics. |
| min_duration_s | 0 | Minimum duration, inclusive |
| skip_empty | true | Remove whitespace-only turns from renderings |
| noise | [noise], [silence], [inaudible] | List of exact noise markers after trimming and lowercasing. Use an empty array to disable. |
| render_batch_size | 250 | Maximum conversations rendered in a SQL group |
| expansion_weight | 0.5 | Prior for expansion accounts, strictly between zero and the original seed weight of one |

## Manual check

Supply a real creation request in `$RUN_FILE` containing a nonempty `seeds` list and optional `params`. The key defaults to its test environment only when registered for test. Set API, ORG and KEY first. Use the returned run identifier as RUN and complete the [Phase 1 import](phase1.md) before preparing.

```sh
curl -fsS -H "X-API-Key: $KEY" -H 'Content-Type: application/json' \
  --data-binary "@$RUN_FILE" "$API/api/v1/$ORG/runs?defer=true"
BASE="$API/api/v1/$ORG/runs/$RUN"
curl -fsS -X POST -H "X-API-Key: $KEY" "$BASE/stages/prepare"
curl -fsS -H "X-API-Key: $KEY" "$API/api/v1/jobs/$JOB_ID"
curl -fsS -H "X-API-Key: $KEY" "$BASE/extraction-queue?offset=0&limit=50"
curl -fsS -H "X-API-Key: $KEY" "$BASE/conversation-meta/$CONVERSATION_ID"
curl -fsS -H "X-API-Key: $KEY" "$BASE/rendered/$CONVERSATION_ID"
curl -fsSG -H "X-API-Key: $KEY" --data-urlencode "account_a=$A" \
  --data-urlencode "account_b=$B" --data 'offset=0&token_cap=8192' "$BASE/pair-timeline"
```

Use the prepare job receipt to set JOB_ID and wait for success. Compare adjacent queue positions against their session timestamps. Pick a URL-encoded conversation ID from the queue, compare its original segment count to your export, and follow one tag through the Phase 1 message endpoint. Check the pair with accounts reversed. Optional `window_start` and `window_end` use offset-aware timestamps and a half-open interval on start time. Repeat preparation with the same inputs and compare the rendered text.

SQL statements were checked on empty DuckDB tables. Verification of real conversation order, exclusions, token budgets for the deployed model and storage performance requires supplied data.
