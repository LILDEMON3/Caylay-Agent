# Phase 11 · Prompt and skill optimization

## Decisions · 2026-12-13

Use DSPy 3.5.0 and its GEPA optimizer. The installed GEPA documentation
describes the five-argument feedback metric and the public instruction
proposer hook. An adapter calls the same application providers as production.
DSPy gets an opaque example number and evolves the instruction text of one
predictor. This keeps DSPy from reformatting an extraction conversation or
sending a second model request. Its own LM cache and history are disabled.
All actual calls, including reflection and the independent purpose check,
use the run-scoped structured gateway. No training of weights occurs.

1. **Select evidence.** The request identifies rated test runs in one
   organization. Only votes for the latest published snapshots are used.
   Pairwise agreement must meet the review settings. Unresolved and missing
   items without a real cited span cannot supply examples. Keep the original
   DuckDB volumes until evaluation finishes. Reading a permanent quote
   alone cannot reproduce a complete conversation or dossier.
2. **Split first.** The seeded shuffle picks held-out people with confirmed
   answers. The training set excludes those people across the selected runs.
   Extractor training also excludes both participants in each held-out
   conversation. Shared speakers can leave the split empty. Stable account IDs
   are needed across runs. Names in free text and independently generated
   shadow IDs cannot be reliably de-duplicated across runs.
3. **Reflect.** In gepa.py, ProductionAdapter.metric returns the ordinary
   scoring function's accuracy, review comments, associated quote feedback
   and validation notes. A negative example rewards avoiding a known error
   only during search. GEPA compares mutations on a subset of the training
   people. Its validation set never contains the final held-out people.
   A proposal must fit the byte limit, preserve skill front matter and pass
   an independent checker comparison against the original purpose. That
   semantic check can err. Human review of the diff remains essential.
4. **Compare.** A single checked proposal is selected from the search.
   If GEPA retains only the seed, an actual checked mutation can still go
   through the independent gate. The production version and the proposal run
   on identical held-out test inputs. The production environment supplies
   only its active version. No production transcripts enter evaluation.
   An eligible proposal must match or beat accuracy, quote validity and
   high-confidence calibration. Zero valid predictions or absent calibration
   on either side blocks promotion. A changed rejected answer earns no
   release credit because only confirmed answers enter this comparison.
5. **Review.** Both eligible and rejected scored proposals are saved as
   inactive test versions with parent, diff, scores and optimization ID.
   Only explicit promotion can select them. Production promotion checks
   the active baseline again, so a changed production version invalidates
   the earlier comparison. A rejected candidate remains inspectable.

## Scope and limits

For extraction the production predictor supplies the actual catalog,
rendering, chunking, schema and restored IDs. Evaluation uses the first
matching claim for the rated question, verifies its citations against the
source conversation and interprets explicit, behavioural and weak strength
as high, medium and low confidence. This is a calibration proxy. For agent
skills and prompts the research evaluation gateway uses one dossier and
one verdict with production validation. It does not replay a full agent
team, tool sequence or expansion. Quote validity here measures predictions
with valid evidence, including missing predictions as failures. Semantic
support still needs human review. The gate measures the selected component
and sample only.

Organization migration `o0004_optimization` follows the rating migration.
The optimization record includes requested limits, source and production IDs,
people on each side, the comparison, selected candidate ID and decision.
Choose a request budget within the process settings below.

| Environment variable | Default |
| --- | ---: |
| ORGMAP_OPTIMIZE_MAX_CALLS | 100 |
| ORGMAP_OPTIMIZE_MAX_SECONDS | 3600 |
| ORGMAP_OPTIMIZE_METRIC_CALLS | 20 |
| ORGMAP_OPTIMIZE_HOLDOUT | 0.25 |
| ORGMAP_OPTIMIZE_MAX_EXAMPLES | 20 per split |

GEPA metric evaluations and provider calls are different counts. The database
charges every outbound attempt, including retries, before dispatch. Cached
responses cost no additional call. The deadline blocks new calls and prevents
publication after expiry. An in-flight call may finish later under its own
network timeout. A failed trial cannot be replayed to reset the ledger.
Use the job endpoint for worker failures. After a process crash a running
record can outlive its job. Inspect job leases before starting a new trial.

## Manual checkpoint

Configure extractor, researcher and checker endpoints, migrate both schemas
and ensure a version is active in each. Use two independent test keys for
the paired sample. ORG is the URL through /api/v1/$ORG_ID, AUTH a complete
test authentication header and API the URL through /api/v1. Choose an idle
rated run and an actual component name from /versions.

```sh
curl -f -H "$AUTH" "$ORG/agreement"
curl -f -H "$AUTH" "$ORG/versions"
curl -f -H "$AUTH" "$ORG/optimize" -H 'Content-Type: application/json' \
  -d "{\"run_id\":\"$RUN_ID\",\"kind\":\"prompt\",\"name\":\"extractor\",\"max_calls\":100,\"seconds\":3600}"
curl -f -H "$AUTH" "$API/jobs/$JOB_ID"
curl -f -H "$AUTH" "$ORG/optimize/$OPT_ID"
curl -f -H "$AUTH" "$ORG/versions"
```

The POST returns 202 and both IDs. Optional additional_runs is an array of
other rated run UUIDs. Set seed to change the deterministic split. For a skill
use kind skill and its registered name. Look for eligible or rejected, inspect
the comparison and diff, then follow phase10.md for any human approval.
An unavailable model, expired evidence, inadequate agreement, empty split
or exhausted budget can prevent a scored candidate. No real model evaluation
or promotion is implied by the offline checks.
