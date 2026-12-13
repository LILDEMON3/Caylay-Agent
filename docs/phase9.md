# Phase 9 · Assembly and corrections

## Decisions · 2026-12-12

1. The results port reads temporary research tables, then stores append-only
   PostgreSQL revisions (migration `o0002_results`). A revision includes the
   original inputs, cards, flags and edge parameters. This costs extra space,
   but corrections survive volume expiration. The run row lock and
   `IS NOT DISTINCT FROM` in publish_snapshot.sql prevent a stale writer from
   silently losing an edit, including simultaneous first publication.
2. In reconcile.py the sort key puts humans last, newest last within source.
   The winning fact keeps verified spans. A checker downgrade moves confidence
   down one step. Pending seeds are separate from evidence-backed removals.
3. In tree.py Edmonds maximizes total confidence across manager → report
   candidates, with a synthetic root option for each person. Cycle contraction
   replaces a cycle with one vertex, then breaks an internal edge when restoring
   the incoming edge. Dropping root edges therefore leaves an acyclic forest.
   `parentId` is placement. `fields.manager` remains the verdict. A difference
   is flagged. Conflicts get one additional research pass with deterministic
   queue IDs. Synchronous corrections never call research.
4. Other-unit links indicate matching functions, not confirmed identity.
   Service links reflect available manager and reports facts only. A direct
   above-band edge is flagged for head review because no dedicated head
   verdict is available. A shadow with a member or above verdict is eligible
   like any other person. An unclassified shadow stays in the external list.
   Expansion rounds reflect first query. A person never queried has a null round.

## Settings

The process environment prefix is `ORGMAP_ASSEMBLY_`. The defaults are
`LOW=1`, `MEDIUM=2`, `HIGH=3`, `ROOT_WEIGHT=0`, `MAX_REPORTS=30`, `MAX_DEPTH=10`.
Reassembly from a correction uses the saved policy.

## Manual checkpoint

After migration, use a completed research run, its original run ID, an
authorized header in AUTH and a URL-encoded person ID. RUN is the URL ending
in /api/v1/$ORG_ID/runs/$RUN_ID. The examples use test.

```sh
curl -f -H "$AUTH" -X POST "$RUN/stages/assemble" -H 'Content-Type: application/json' -d '{}'
curl -f -H "$AUTH" "$RUN/tree"
curl -f -H "$AUTH" "$RUN/persons/$PERSON"
curl -f -H "$AUTH" "$RUN/flags"
curl -f -H "$AUTH" "$RUN/corrections" -H 'Content-Type: application/json' --data-binary @correction.json
```

Wait for the job to finish before reading. Join nodes and above for charting.
Inspect seeds, links, flags, saved quotes and their href values. Context links
require unexpired source data. For correction.json supply snapshot_id from
the tree, person_id, question, value, reasoning and evidence_ids from the
cards. Expect an immediate revised tree. Repeating the same body should give
409. Verify elapsed time on real data. No timing or data claims are implied.
