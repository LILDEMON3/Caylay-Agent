# Phase 4 · Conversation extraction

## Decision log · 2026-12-12

Use one frozen catalog and prompt per run. The local adapter records defaults in the run
workspace when a registry is unavailable at wiring time. With the version service injected,
`pinned` reads the run snapshot and `pin_default` supplies missing defaults. The starter
catalog includes relations and dialogue acts. Unit, function, level and topic start with
only `other` until the organization supplies its own vocabulary. Review the
`catalog_proposals` view before publishing replacements.

In `schema.py`, `Literal[ids]` compiles option IDs into JSON Schema. Unions keep the
function and level lists distinct even though the two share a section. Pydantic repeats
validation locally and checks segment coverage. The fixed contract follows the versioned
instructions and the conversation is a separate message. With provider hints enabled, the extractor disables thinking
to avoid empty structured responses. Research requests high reasoning effort with the same setting. [Phase 8.1](phase8-1.md) disables both hints by default for Gemma and adds parallel extraction windows and context-aware splitting.

`page.sql` selects only the earliest pending date. Each thread reads one conversation,
makes the model call outside the workspace lock and commits a complete batch. The program
fingerprint covers model, instructions, catalog, schema and split policy. Unchanged
conversations skip dispatch. Partial work reuses only validated responses inside that
run's database. A separate run gets its own cache. The work queue is regenerated at
stage entry, so an interrupted worker can resume. Rerun dependent stages after changing
the source data. Split requests retain the header and whole segments. Later overlapping
labels replace earlier ones. Claims cited entirely in the overlap are counted once.

## Settings and limitations

Export process variables with prefix `ORGMAP_LLM__`. For each enabled role
(`EXTRACTOR`, `RESEARCHER`, `CHECKER`) append the role and a second double underscore,
then `MODEL`, `BASE_URL` or `API_KEY`. All three are required to use a role. Supply keys
from a secret store. Set optional `INPUT_PER_MILLION` and `OUTPUT_PER_MILLION` prices
in a common currency per role. Missing usage or prices yield null costs.

Global suffixes are `TIMEOUT_S` (120), `ATTEMPTS` (3 transient attempts),
`BACKOFF_S` (1 second, doubles), `PARALLELISM` (4 per client),
`INPUT_CAP` (80000) and `OVERLAP` (2 segments). The cap counts UTF-8 bytes of the
prompt and conversation as a conservative token estimate, excluding provider framing
and response-format overhead. Allow headroom for that overhead and output. A single
oversized segment fails visibly. Invalid output gets one retry. The endpoint must support
JSON schema responses and the configured role's thinking option. The audit table includes
sensitive raw responses. Restrict access and retention with the workspace.

## Manual demo

With a prepared test run, set `RUN_URL` to the API base plus
`/api/v1/{organization_id}/runs/{run_id}`. Start extraction and wait for the job before requesting usage.

```sh
curl -fsS -X POST "$RUN_URL/stages/extract?env=test" -d '{}' -H 'Content-Type: application/json'
curl -fsS "$RUN_URL/llm-usage?env=test"
```

Expect a job ID, then rows grouped by purpose, model and prompt fingerprint with
call, error, token, known cost and unpriced counts. On the idle workspace inspect
`claims_raw`, `segment_acts` and `extracted`. Repeat the stage unchanged and compare
call counts. No provider request should be needed. Live provider behavior and spend
require your endpoint and data and have not been measured here.
