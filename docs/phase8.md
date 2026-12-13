# Phase 8 · Research agents and expansion

[Phase 8.1](phase8-1.md) extends these roles with dynamic read-only helpers,
conversation summaries, provider-specific settings and shared inference limits.

The final research step is [orchestrator chart review](phase9.md).
It runs after expansion and the last structure questions, before publication.
See the [agent configuration directory](../orgmap/shared/agent_config/README.md)
for role grants, prompts, tool definitions, skills and catalog defaults.

## Runtime decisions recorded 2026-12-13

The installed Deep Agents 0.3.3 package exposes `create_deep_agent`, `SubAgent`, middleware, backend factories, skills, checkpointing, a store and human interrupts. Its public factory does not accept `HarnessProfile`. The integration uses the installed interfaces directly. It also uses LangChain 1.6.0, langchain-openai 1.8.9, LangGraph 1.3.3, langgraph-checkpoint-postgres 3.3.0 and langchain-mcp-adapters 0.3.2. Review the locked versions before upgrading.

1. **One assigned question per thread.** The scheduler leases work before calling the model. Each orchestrator receives the question, item ID, person or cluster ID, detail and specialist name. The worker starts up to the configured number of independent threads. The `task` tool serializes specialist calls within a thread. A specialist receives a fresh message with the task description, its own instructions and grants, and thread state including notes. It does not receive the orchestrator's conversation. The shared board connects separate threads. A returning agent cannot declare the queue complete. The scheduler checks ownership, retries unclosed items and stops on a repeated failure.
2. **Factory defaults and local controls.** Deep Agents adds todo lists, skill discovery, filesystem tools, subagents on the orchestrator, summarization, provider prompt caching where supported, and tool-message repair. Custom middleware filters visible tools, checks every actual call and rejects delegation outside the assigned specialty, including the library's implicit general-purpose agent. The factory adds human approval middleware when configured. The composite backend mounts read-only skills at `/skills/` and state-backed notes at `/scratch/`. The default is an empty read-only backend. No memory files, shell backend, host mount or model-accessible permanent store is configured.
3. **Configuration is rebuilt per invocation.** Read the run's pinned prompts, config, skills and organization catalog. Missing built-ins are pinned on first use. The six skill bodies cover research procedure, SQL views, graph trade-offs, evidence, board etiquette and local terminology. Roles may remove grants inside their predefined maximum. The run stores a canonical SHA-256 fingerprint in `runs.versions.research_hash`. A mismatch prevents continuation under a different configuration. Credentials stay outside this hash and all prompts.
4. **Approval and recovery.** The worker pauses on configured human interrupts and records the thread ID and actions as an approval finding. Automatic expansion has a separate batch approval before any fetch. Restarting a worker reclaims outstanding research threads, reads the matching graph state and resumes pending work. Keep the volume accessible to both legs with working POSIX locks. A checkpointer alone cannot restore a missing run workspace.
5. **Expansion follows membership review.** Only medium or high confidence members or core members with partial coverage qualify. The sweep uses original seeds and down-weighted expansion accounts. Stop for no candidates, caps, unavailable boundary measurements, non-improving conductance or growing drift from the original seeds' largest community. The ledger records proposals and stop reasons. Successful rounds replay ingestion through entity resolution, then reopen membership with the new evidence. The worker completes structure after expansion stops.

## Deployment

Use the organization migrator for initial setup, after the regular organization schema migrations. Run once per authorized schema and again after reviewing library migration changes. The setup command creates the library tables via its own `setup()` methods and grants the runtime login checkpoint DML. It does not grant schema creation or agent memory writes. Keep migrator credentials out of the worker deployment.

```sh
uv run python -m orgmap.app.cli.agent_storage --id "$ORG" --env test
```

Each active research invocation opens one additional psycopg connection to the registered organization database. It verifies the login, database and schema and uses autocommit, dictionary rows and restricted checkpoint deserialization. Checkpoints can include transcript content. Retain them only for the recovery window. The cleanup statements match the run UUID followed by a slash, scoped to the authorized schema.

Configure both researcher and checker endpoints as for extraction. The chat model requests high reasoning effort when provider hints are enabled and requires provider token usage metadata. Missing accounting stops the worker. No model endpoints, budgets calibrated on real usage, API credentials or MCP deployment were supplied for a live run.

Optional MCP is disabled by default. Set `ORGMAP_MCP_URL`, `ORGMAP_MCP_TOKEN`, `ORGMAP_MCP_ORGANIZATION_ID` and `ORGMAP_MCP_ENV` in the process environment. The endpoint must use HTTPS, enforce a restricted read-only database role and serve a reviewed `read_run_summary` tool with organization_id, env and run_id fields. The adapter binds the authorized scope and exposes no model-controlled query text. It cannot verify remote PostgreSQL grants. Other server contracts require an adapter review.

## Starting limits

The prefix is `ORGMAP_RESEARCH_`. Deploy settings before the first version pin. Subsequent changes to versioned policy require a new approved config version.

| Setting | Default | Scope |
| --- | --- | --- |
| WORKERS | 2 | Concurrent orchestrator threads |
| RECURSION_LIMIT | 80 | Graph steps per invocation |
| MAX_ATTEMPTS | 3 | Leases before an unclosed answer fails the stage |
| AGENT_CALLS / RUN_CALLS | 40 / 30000 | Tool dispatches per role and thread, and across the run |
| AGENT_TOKENS / RUN_TOKENS | 120000 / 20000000 | Reported agent chat tokens |
| AGENT_SECONDS / RUN_SECONDS | 900 / 43200 | Per question and per active stage invocation |
| MAX_ROUNDS | 3 | Additional communication fetch rounds |
| MAX_NEW_PER_ROUND | 50 | New accounts per round |
| MAX_TOTAL_ACCOUNTS | 300 | Original and expanded query accounts combined |
| APPROVAL / APPROVE_MERGES | true / true | Pause for expansion or person merge review |

Agent token counts are booked after a model response. Concurrent responses can cross the configured limit before the next dispatch. The agent budget does not cap separate structured contest, critique, extraction or library summarization calls. Tool and chat counters persist across restarts. Wall-clock timeouts restart on resumption. Provider-side limits remain necessary for a hard spending ceiling.

## Manual inspection on supplied data

Start with the same environment variables used for [the research tool demo](phase7.md). The run must already have completed entity resolution. Pass the original run window and ingestion settings when scheduling a separate research job. The stage can make real model and communication API calls.

```sh
curl -fsS "$RUN/stages/research" --json "$RESEARCH_PARAMS"
curl -fsS "$RUN"
curl -fsS "$RUN/findings"
curl -fsS "$RUN/findings?kind=approval"
```

Expect HTTP 202 and a job ID, followed by progress or a pause. Review the requested actions. To resume, add `research_thread` copied verbatim from the relevant finding and `research_decision` set to `approve` or `reject` to the same stage parameters. Submit with a fresh idempotency key if using explicit keys.

```sh
curl -fsS "$RUN/stages/research" --json "$REVIEWED_PARAMS"
```

Look for unresolved questions and checker flags before assembly. Diagnose failed agents with the current run's Opik spans, findings, `agent_tool_calls`, `llm_calls` and `expansion_rounds`. Reinvoking with the same pinned configuration must preserve the fingerprint. An integration run with real transcripts, provider compatibility, checkpoint recovery across legs and MCP access are still operator checks.
