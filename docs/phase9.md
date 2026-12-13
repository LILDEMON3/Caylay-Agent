# Organization report and corrections

## What decides a reporting line

After the last expansion and structure round, the research orchestrator reviews
every research subject, including unplaced people. Its pinned
[chart prompt](../orgmap/shared/agent_config/prompts/research.py) asks for
one placement per person with a short explanation. A manager requires both the
manager ID and a specific accepted verdict ID. The orchestrator can decline any
candidate by returning both IDs as null. No confirmed manager can mean either
insufficient evidence or a person at the top of the observed organization.

1. The [reader](../orgmap/dal/repositories/duckdb/assembly/reader.py) joins
   accepted citations to original transcript segments and conversations.
   [citations.sql](../orgmap/shared/sql/duckdb/assembly/citations.sql) converts
   zero-based, end-exclusive character offsets to DuckDB's one-based substring
   positions. Missing, blank or changed quotes stop publication.
2. [ChartEvidence](../orgmap/bl/assembly/plan.py) resolves approved account
   merges and offers every accepted direct manager or inverse direct report
   verdict for the right person. Alternatives and statistical scores alone
   cannot establish a placement. Graph tools, including the Edmonds preview,
   remain available for exploratory research.
3. The [final review](../orgmap/bl/research/agents/chart.py) runs in batches
   of eight under the existing model, time, tool and token limits. It includes
   relevant prior ancestor chains, candidate IDs and up to 450 characters per
   quote. Shortened excerpts are marked. The final pass can read sources,
   dossiers, transcripts and findings within its grants. It has no verdict
   editing tools. It can choose among competing links or leave them open.
   Earlier batches bind later ones, so batch order can affect ambiguous cycles.
4. A checkpoint thread depends on the run, configuration, evidence and batch
   contents. An interrupted model call can resume from the saved thread.
   Invalid output gets feedback within the attempt limit. Only a complete plan
   is saved to DuckDB. The worker fails if it cannot obtain a valid plan.
5. [Assembly](../orgmap/bl/assembly/tree.py) verifies the evidence digest,
   complete coverage, unique people, accepted pairs and an acyclic graph. It
   copies the selected source and explanation to each manager fact. An
   unselected direct report stays out of the published facts. Contradictions,
   unplaced members, cross-unit links, unusual depth and span can trigger one
   further research pass. A missing or stale plan requires fresh research.
   No fallback ranking chooses a replacement manager.

## What survives workspace cleanup

Each revision lives in the existing PostgreSQL `tree_snapshots` JSON columns.
The snapshot includes input account mappings for reported people, the display
name of the organization, pinned vocabulary labels, the plan, verified spans,
cards, flags and policy. A download renders a single revision on demand. It
needs neither the model nor the DuckDB volume. Treat downloaded files as
sensitive transcripts. The workspace TTL cannot remove copies saved by reviewers.

The HTML document has three sections. The first is a six-column table with original
IDs, name, function and organization, position in the organization, manager,
and quotes with inferences. Merged accounts share one row. A shadow without a
supplied account uses a labeled person ID. Each fact carries its own rationale,
confidence and verbatim evidence. Conversation and message IDs accompany every
new quote. The UTC timestamp is the start of the cited segment, calculated
from the conversation start and offset in seconds. An absent offset gives a
labeled conversation start only. A segment timestamp is not a word timestamp.

The second section lists every verified mention group. The count is the
number of verified mention claims in the current cluster, including repeated
mentions without a known account. It is not a count of distinct speakers or
a literal word search. Each occurrence keeps its selected quote, message ID,
conversation ID and timing. Identity decisions also carry their own quotes
and explanation. Splits and merges affect grouping. The same spelling can
refer to different people.

An agent-confirmed account link shows the person's original IDs and whether
each is an input account, a later expansion account or a known contact.
A resolved shadow appears in the people table and graph even without a
manager. Unresolved groups appear only in the mention table. Frequency or
name similarity alone cannot place anyone on the chart. A pre-feature
revision has no saved mention table and the report says so explicitly.

The third section is an embedded SVG. Managers appear above their reports.
Disconnected people remain visible. The separate SVG download uses the same
layout and parent IDs. Both exports work offline. Print the HTML in landscape
or zoom the SVG for a large hierarchy.

## Configuration and compatibility

Set `ORGMAP_ASSEMBLY_MAX_REPORTS` (default 30) and
`ORGMAP_ASSEMBLY_MAX_DEPTH` (default 10) for review flags. The old confidence
weights and root weight no longer select edges. Deploy API, UI and workers
together. Finish old in-flight runs on their pinned worker version. The new
prompt and chart contract change the research fingerprint. Start a new run
for orchestrator review of old data. Never clear a run's research hash.

Older snapshots remain readable and downloadable with a historical notice in
the HTML. They may contain algorithmic placements and lack original IDs or
source times. Editing a pre-chart result returns 409. No reporting edges or
timestamps are reconstructed for it.

## Manual review with real data

Use a new run that completed research and assembly, with a URL-encoded
organization ID. The following commands use the test environment.

```sh
API=http://127.0.0.1:3010/api/v1
RUN="$API/$ORG_ID/runs/$RUN_ID"
REV=$(curl -fsS "$RUN/tree?env=test" | python -c 'import json,sys;print(json.load(sys.stdin)["snapshot_id"])')
curl -fS "$RUN/report?env=test&snapshot_id=$REV" -o organization.html
curl -fS "$RUN/graph.svg?env=test&snapshot_id=$REV" -o organization.svg
curl -fsS "$RUN/persons/$PERSON?env=test&snapshot_id=$REV"
curl -fsS "$RUN/flags?env=test&snapshot_id=$REV"
```

Open the HTML offline. Compare a manager cell with the same edge in both
images. Compare the cited message, timestamp, speaker and text with the
source while the workspace exists. Check an unresolved person and confirm
the chart leaves them without a manager. Check the same revision again after
normal workspace expiry. Full transcript context can expire.

For a correction, supply `snapshot_id`, `person_id`, `question`, `value`,
`reasoning` and existing `evidence_ids` from the cards in a local file.

```sh
curl -fsS "$RUN/corrections?env=test" -H 'Content-Type: application/json' --data-binary @correction.json
```

An accepted correction publishes a new revision without model calls. Human
choices take precedence. Cyclic manager edits return 422. A run lock and
expected revision check reject stale edits with 409. Download the original
revision again to confirm the correction left it unchanged.
