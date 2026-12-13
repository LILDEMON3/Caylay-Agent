# Phase 10 · Review and version history

## Decisions · 2026-12-12

A registry operator applies `r0002_base` with the existing migration command.
Use `python -m orgmap.app.cli.migrate registry upgrade` followed by the
organization upgrade separately in test and prod (see MIGRATIONS.md).
The registry role can read shared prompts and skills only. The operator curates
`public.base_versions(kind,name,purpose,body)` as immutable rows. No shared
catalog, extractor prompt or organization overlay can be imported. An explicit
import copies text and its base ID to one test schema. Updating the library
cannot change an existing run.

Organization revision `o0003_feedback` uses one versions table across kinds.
Draft content is immutable. `active` separates an evaluated candidate from the
version selected for new runs. In versions.py the first use of an unconfigured
component records its shipped default with a deterministic ID. Existing runs
keep that exact ID when defaults change. Future content changes require a
draft and switch. In the PostgreSQL adapter, a transaction-scoped advisory
lock and expected_active check serialize switches for one kind and name.
The active version retires when replaced and can be restored by ID in the same
schema. Each switch records the authenticated key's opaque client ID.
Deploy with one high-entropy key per reviewer. Shared keys collapse votes.

The review service attaches each vote to a tree revision. Node and edge targets
are person IDs (the report for an edge). Quote and verdict targets use
evidence_id and verdict_id from the card. Missing targets are the absent
person's stable ID. A correct node confirms its current facts. More specific
errors affect just the indicated field. The last vote per target per key
wins, including `cant_tell`, which supplies no scored facts. Counts are per
judgment, so overlapping node and verdict ratings can contribute separately.
Agreement is exact pairwise label agreement among independently rated nodes
within the environment. Select a sample and give each node to two reviewers.

The score endpoint defaults to the current snapshot. It reports null for
empty denominators. Manager precision uses judged predictions. Recall assumes
each judged manager question expects an edge, including a wrong manager and
missing predictions against confirmed references. Unresolved rate uses the
recorded questions, calibration the high-confidence votes. To compare runs,
supply a reference run with stable person IDs. A changed negative verdict
needs fresh review. Replacement quotes without matching rated spans have
unknown support. Snapshot-specific reviewer votes from the reference run
remain distinct across revisions.

## Configuration

Set process environment variables. `ORGMAP_REVIEW_ENABLE_PROMOTION=false`
blocks production promotion and rollback by default. Production writes
also require a prod key. A human-edited version requires a completed test
run with published results using that version. A GEPA proposal requires
the recorded held-out gate against the still-active production baseline.
Additional defaults are `ORGMAP_REVIEW_CALIBRATION_TARGET=0.95`,
`ORGMAP_REVIEW_MIN_PAIRED_NODES=1`, `ORGMAP_REVIEW_MIN_AGREEMENT=0.75` and
`ORGMAP_REVIEW_SKILL_BYTES=15360`. Increase the minimum sample for real reviews.

## Manual checkpoint

Set ORG to the URL ending in /api/v1/$ORG_ID and RUN to "$ORG/runs/$RUN_ID".
AUTH is the test client header. Read the rubric before rating. Supply
snapshot_id, target_type, target_id, label and comment in vote.json. Use a
second key to independently rate a sample. Check agreement and counts.

```sh
curl -f -H "$AUTH" "$ORG/rubric"
curl -f -H "$AUTH" "$RUN/ratings" -H 'Content-Type: application/json' --data-binary @vote.json
curl -f -H "$AUTH" "$RUN/ratings"
curl -f -H "$AUTH" "$RUN/score"
curl -f -H "$AUTH" "$ORG/agreement"
curl -f -H "$AUTH" "$ORG/versions"
curl -f -H "$AUTH" "$ORG/versions" -H 'Content-Type: application/json' --data-binary @draft.json
curl -f -H "$AUTH" "$ORG/catalogs" -H 'Content-Type: application/json' --data-binary @catalog.json
curl -f -H "$AUTH" "$ORG/catalogs/unit"
curl -f -H "$AUTH" "$ORG/library"
curl -f -H "$AUTH" -X POST "$ORG/library/$BASE_ID/import"
curl -f -H "$AUTH" "$ORG/versions/$KIND/$ID/promote" -H 'Content-Type: application/json' --data-binary @test-approval.json
curl -f -H "$AUTH" "$OTHER_RUN/score?reference=$RUN_ID"
curl -f -H "$PROD_AUTH" "$ORG/versions/$KIND/$ID/promote?env=prod" -H 'Content-Type: application/json' --data-binary @prod-approval.json
curl -f -H "$PROD_AUTH" "$ORG/versions/$KIND/$OLD_ID/rollback?env=prod" -H 'Content-Type: application/json' --data-binary @rollback.json
```

Draft fields are kind, name, body and purpose. Use the exact component name
shown by versions. A catalog is the entire six-kind document defined in
OpenAPI. For approvals send expected_active as the destination's current
UUID or null when no version is active. Inspect the diff, promote to test,
run the new version, compare scores, then explicitly approve for prod.
Rollback expects the ID you just activated. Check that an old run retains
its pins. API examples require your real resources and credentials.
