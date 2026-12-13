# Phase 5 · Verification and grading

## Decision log · 2026-12-12

Use Python string positions in the stored segment, with a zero-based start and an exclusive
end. Normalization expands some characters and collapses whitespace. `normalize` tracks
the original interval for every resulting character, so a case or spacing difference in
a real quote can still be exact. The slice retains the actual punctuation and spacing.
A valid segment ID is required even if another segment contains the supplied words.

`align_quote` first checks that segment, then nearer segments in the conversation. The
stage consults the run's pair timeline only when no exact match survives locally. An
exact match elsewhere takes precedence over a local fuzzy match. RapidFuzz locates the
best partial span and compares the entire supplied quote with that span. This second
score prevents a short source fragment from validating a longer invention. The default
cutoff is 90 inclusive. Set `ORGMAP_LLM__FUZZY_THRESHOLD` globally or
`ORGMAP_LLM__SOURCE_THRESHOLDS` as a process JSON object mapping transcript source IDs
to scores in (0, 100]. A missing citation rejects the whole claim.

`grade` records speaker attribution. `strength` records support. Unknown speakers cap
strength at weak. Since a directed or relation clue can become the only support after
other evidence is rejected, the independent checker reviews every statement in those
two sections, including weaker ones. This conservative policy costs more calls.
The checker receives original slices and speakers, excluding the extractor's strength.
A lower assessment wins and unsupported claims carry no accepted evidence. Configure a
separate checker model family with the role settings in [phase 4](phase4.md).

New grades and evidence replace the previous complete publication in one transaction.
If verification fails, retry it before relying on downstream data. The previous publication
can be stale until the replacement succeeds. Valid checker responses are cached per run.

## Manual demo

Use the same authenticated test run as [phase 4](phase4.md). Wait for the job to finish.

```sh
curl -fsS -H "$AUTH_HEADER" -X POST "$RUN_URL/stages/verify?env=test"
curl -fsS -H "$AUTH_HEADER" "$RUN_URL/verification/metrics?env=test"
```

Expect one row per extractor, version, source and reason. A null reason counts accepted
claims. The total rejection rate repeats across reasons, and each non-null reason has its
own share of all claims. Before the first publication the report is empty.

Review a real claim with normalized spacing and one whose words are absent from every
message in the pair. The former should point at a source slice. The latter should have
`quote_not_found`. This query should yield no discrepancies in the idle workspace.

```sql
SELECT e.evidence_id FROM evidence e JOIN transcript_segments s USING (msg_id)
WHERE e.quote <> substr(s.text, e.start_char + 1, e.end_char - e.start_char);
```

No transcript or live checker was supplied for this check.
