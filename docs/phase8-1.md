# Phase 8.1 · Delegation and context limits

## What happens when an agent wants to read a conversation?

The agent can call `summarize_conversation` with just the conversation ID. It can
also specify a question such as “Which decisions needed approval, and who gave it?”
The worker reads that conversation inside the same organization, environment and
run. Only a compact report goes back to the requesting agent. The agent can then
retrieve a specific message to check its exact wording.

The original [Phase 8](phase8.md) scheduler still assigns one question at a time
to each thread. The orchestrator uses `task` for the designated specialist. The
orchestrator, each specialist and their helpers can also create their own read-only
assignments at any point, subject to the run policy. A typical investigation is

```text
Orchestrator
└── task → structure researcher owns the manager question
    ├── investigate → compare approvals and assignments
    │   └── summarize_conversation → review a particular conversation
    └── investigate → look for evidence against the leading candidate
```

Every arrow to a helper starts a separate LangGraph conversation on the researcher
model. The parent supplies the question and focus. The child receives the assigned
person, work question, task description, a report schema and a limited set of tools.
It does not inherit the parent's message history. The parent waits for the reports.
Delegation is a model choice. Each question can also be answered directly.

## How a researcher chooses a task

These are **internal model tools**. The public HTTP tools do not provide a way to
start arbitrary agents. The examples show the model's argument format. Substitute
IDs from an existing run.

```json
{
  "conversation_id": "<conversation_id>",
  "question": "Which decisions needed approval, and who gave it?"
}
```

For work beyond summarization, `investigate` accepts a list of jobs. The default
`custom` role lets the caller describe the work in its own words and optionally
pick up to 12 permitted read tools. The caller can batch independent jobs.

```json
{
  "jobs": [
    {
      "focus": "<person_id>",
      "question": "Check whether the approvals were temporary cover during an absence.",
      "tools": ["get_dossier", "get_sources", "search_mentions"]
    },
    {
      "specialty": "counterevidence",
      "focus": "<person_id>",
      "question": "Look for evidence of a different reporting line."
    }
  ]
}
```

| Specialty | Available evidence |
| --- | --- |
| `custom` | Defaults to dossier, sources, mentions, transcripts and text search. Can select other permitted read tools, including graph queries and the approved SQL views. |
| `summary` | Worker supplies pages of one eligible conversation. The shortcut above selects this specialty. |
| `name`, `transcript` | Dossier, original messages, verified claims, mentions and transcripts |
| `account`, `mention` | Identity candidates, accounts and references |
| `community`, `graph` | Community metrics or the wider graph catalog |
| `manager` | Transcript evidence, hierarchy metrics and initiation balance |
| `counterevidence` | Transcript evidence, findings and observation coverage |

[The grant definitions](../orgmap/shared/agent_config/tools/permissions.py) give the exact
sets. The originating research role sets the maximum read permissions for the
whole branch. A child may ask a different specialty for help within that boundary.
The optional `tools` list narrows the current helper's direct reads. Helpers have
no queue mutation, approval, entity mutation, verdict, filesystem or MCP tools.
Only the assigned specialist can submit a verdict. The structured extractor,
checker, advocate and judge run individual calls outside this delegation tree.

Calling `investigate` with `{"jobs":[]}` lists saved leads for the same work item
and read permissions. Repeating an identical job returns the saved report. The
deduplication key covers the work item, specialty, focus, whitespace-normalized
question, requested tools and read grants. Rephrased questions can consume new slots.
A child cannot wait for an unfinished ancestor. Duplicate calls share a lock.

## Conversation coverage and evidence

[The summary worker](../orgmap/bl/research/agents/summary.py) reads eligible turns
in segment order. The source query checks the tag map created during preparation.
A page contains up to 32 turns and 4,096 Unicode characters of message text. A long
turn continues at the saved character offset with its original message ID.

The worker controls the cursor. On each new page it replaces the child message
history with the task, previous report and new page. It stops at the last eligible
turn. Reaching a budget or losing the lease can interrupt the work. A saved
intermediate page is never published as the completed summary.

A report contains `hypothesis`, `confidence`, `summary`, `supporting_claim_ids`,
`contradicting_claim_ids` and `evidence_msg_ids`. Each ID list accepts up to eight
entries. The worker rejects unknown messages, unverified claims, a claim on both
sides and summary references from another conversation. Uncited leads must use
low confidence. Summaries can omit details or contain reasoning errors even when
the IDs exist. Use `get_sources` for original evidence. Final decisions still
require aligned quotations and independent review.

The checker now sees the person, question, proposed answer and evidence. It receives
neither the researcher's rationale nor the initial confidence. Using the same model
for all three roles still permits correlated errors. Manager advocates evaluate
candidates concurrently and the judge receives their results in stable order.
After the last research round, the orchestrator [selects the reporting lines](phase9.md).
Assembly can send flagged decisions through one more research review pass.
This also repeats chart review against any changed evidence.

## Configure the inference server

Export settings in the worker process and any API process that performs model calls.
Use OpenShift environment variables or local shell exports. The model loader reads
the process environment. Keep these values out of the general application `.env`.
Use the exact model alias served by your infrastructure. The example assumes all
three roles share one OpenAI-compatible deployment and the upstream credential is
already available in the process environment.

```sh
for role in EXTRACTOR RESEARCHER CHECKER; do
  export "ORGMAP_LLM__${role}__MODEL=gemma-4-31b-it-fp8"
  export "ORGMAP_LLM__${role}__BASE_URL=${INFERENCE_BASE_URL:?}"
  export "ORGMAP_LLM__${role}__API_KEY=${INFERENCE_API_KEY:?}"
done
export ORGMAP_LLM__CONTEXT__TOKENIZER=server
export ORGMAP_LLM__CONTEXT__TOKENIZER_PATH=/tokenize
export ORGMAP_LLM__GLOBAL_SLOTS=4
```

The upstream client expects a nonempty credential. Incoming Cornucopia HTTP
requests remain keyless. The base URL should include the chat API prefix, usually
`/v1`. The tokenizer path replaces that prefix on the same origin. The server must
support POST requests with `model` and either `prompt` or `messages` plus optional
`tools`. The response must provide `count` and may supply `max_model_len`. Use the
same tokenizer and chat template as generation. The tokenizer receives sensitive
content. Protect it like the inference endpoint.

The serving stack must support tool calls, JSON Schema responses and token usage
metadata. Check model alias, parser and chat template on the test leg first. The
gateway omits provider-specific thinking and reasoning hints for aliases containing
`gemma`. For other aliases the old hints remain enabled. Set
`ORGMAP_LLM__PROVIDER_HINTS=false` to disable them explicitly.

### Limits and behavior

The following suffixes use `ORGMAP_LLM__CONTEXT__`. These are operating defaults,
not a measurement of the model's capacity.

| Suffix | Default | Behavior |
| --- | ---: | --- |
| WINDOW | 65536 | Upper bound. A smaller server-reported limit wins. |
| TARGET | 32768 | Target input after compaction |
| OUTPUT | 8192 | Maximum generated tokens reserved for a normal call |
| REPORT | 2048 | Helper generation cap and maximum accepted serialized report size |
| DELEGATE_AT | 0.60 | Add a delegation reminder when a capable agent crosses this fraction of usable input |
| COMPACT_AT | 0.75 | Start trimming older tool results toward the target |
| TOKENIZER | auto | Server for Gemma aliases, conservative UTF-8 byte estimates otherwise. Explicit choices are `server` and `bytes`. |
| TOKENIZER_PATH | /tokenize | Same-origin tokenizer route |

Keep `TARGET + OUTPUT <= WINDOW`, `REPORT <= OUTPUT` and delegation below compaction.
Usable input equals the effective window minus the requested output reservation,
a 256-token margin and any structured output schema allowance. The chat count
includes the system prompt and tool definitions. The gateway shortens oversized
tool responses before counting, marks omissions, preserves tool call/result pairs
and measures again after edits. Structured decisions are never silently truncated.
A tokenizer failure in server mode stops dispatch. Byte estimates cannot guarantee
an exact fit with a custom chat template.

Extraction uses bounded concurrent windows and merges in transcript order.
If the measured request is too large, it retries smaller windows split on whole
turns with overlap. One irreducibly large turn or an oversized fixed schema fails
explicitly. Other indivisible requests also fail before generation.

| Process variable | Default | Scope |
| --- | ---: | --- |
| ORGMAP_RESEARCH_MAX_DEPTH | 2 | Dynamic helper generations below the orchestrator or assigned specialist. Zero disables helpers. Maximum six. |
| ORGMAP_RESEARCH_MAX_INVESTIGATORS | 12 | Distinct assignments shared by all branches of one work question |
| ORGMAP_RESEARCH_PARALLEL_INVESTIGATORS | 4 | Concurrent helper model or evidence operations per question |
| ORGMAP_LLM__GLOBAL_SLOTS | 4 | In-flight inference calls sharing the same PostgreSQL registry |
| ORGMAP_LLM__TIMEOUT_S | 120 | Slot acquisition deadline and individual HTTP timeout |

A parent waiting on a child releases capacity. Nested work can run even at a
parallel limit of one. Each helper has its own [agent budget](phase8.md#starting-limits)
and shares the run budget and parent question deadline. A summary page counts as
a read. More helpers can increase total tokens even while reducing peak context.

## Two deployment legs and recovery

Both legs must use the same registry database, slot count and shared run volume.
Each admission opens a dedicated autocommit registry session. PostgreSQL session
advisory locks release when that session disconnects. Use a direct or session-pooled
registry connection. Transaction pooling cannot preserve these locks. Budget an
extra registry connection for each waiting or running call. The inference slot
covers the upstream response. HTTP 429 or 503 delays release of that slot for up
to 30 seconds using numeric Retry-After or the configured backoff. Separate
registries have separate limits. Inference-server limits remain the final safeguard.

Assignments and reports live in the run's expiring DuckDB `investigations` table.
The scheduler recovers pending and running children deepest first. LangGraph stores
each child's messages and page cursor under a run-prefixed PostgreSQL thread.
Existing cleanup covers these checkpoints. An interrupted provider request can be
repeated before its checkpoint commits. Reports are reusable after publication.
Only accepted final decisions flow into durable result snapshots.

No new Alembic migration is needed. Use the [Phase 8 storage setup](phase8.md#deployment)
for each organization schema. Finish older in-flight runs on their original build.
The research fingerprint includes new tool contracts and context settings and will
reject a mismatched resume. For organizations with a pinned role policy, add
`investigate` to each intended role's allowlist in a new approved version. Access
to the summary shortcut also requires `get_transcript`. Apply changes before
starting a fresh run.

## Manual review with real data

1. Use the [test run workflow](API.md#start-a-run-by-name) and wait for research.
   Set `RUN` to the run URL ending in `/api/v1/{organization_id}/runs/{run_id}`.
2. Inspect the tree and the original evidence with these commands.

```sh
curl -fsS "$RUN/investigations?env=test&offset=0"
curl -fsS "$RUN/investigations?env=test&item_id=$ITEM_ID"
curl -fsS "$RUN/tools/get_sources?env=test" --json "$REFERENCE_JSON"
```

Set `REFERENCE_JSON` to a JSON object containing `claim_ids` and/or `msg_ids` arrays
from a completed report. Inspect `parent_id`, `depth`, `origin`, `attempts` and
`status`. Results are newest first, 50 rows per page. An empty list can mean no
agent chose to delegate. Check the pinned policy and tool audit before assuming
an error.

3. In a controlled test deployment, interrupt the worker during a long investigation.
   Allow the replacement worker to reclaim the job using the same volume. Check
   for completed child IDs being reused, pending descendants resuming, and no
   duplicate final decisions. Inspect usage and original messages before rollout.
