# Phase 6 · Evidence for identifying accounts and mentions

## Decision log · 2026-12-13

Keep account evidence, proposed mention clusters and agent decisions separate. A manager
may first be visible when someone asks a colleague for an approval from a third party.
That reference can be worth investigating even if the manager has no account in scope.
Every cluster remains visible, including clusters with zero candidates. Research tools
can link, split or merge groups, or create a shadow person.

### How grouping works

`Resolution.groups` normalizes Unicode with NFKC, folds case and collapses whitespace.
It processes the most detailed hints first, breaking ties by mention ID. Two same-name
references can share a group if their explicit unit, function and level hints agree
where both supply values. Missing hints can supplement a unique compatible profile.
A reference that fits conflicting profiles stays in a separate group. Group identifiers
are derived from the run, normalized name and founding hints. They reproduce for unchanged
inputs. Additional evidence can change a grouping, so review existing agent decisions
after expanding a run.

### What a candidate means

The DuckDB adapter writes the following three tables in a single workspace transaction.

* `account_evidence` covers every account. Its signals include the observation status,
  seed flag, community, profile names, verified names and forms of address, endpoint
  history and highest-volume contacts. Display names from account profiles are source
  metadata. The identity cues have their own claim IDs, strength, grade and source spans.
* `mentions` preserves each verified mention and its original spelling. The speaker
  comes from the aligned segment, even if the quote moved. An unknown speaker remains
  unknown. A cluster can contain references from many different conversations.
* `mention_candidates` contains the distinct references, mentioners, their communities
  and seed flags, co-mentioned names, and accounts found through **any** of three
  signals. Name similarity uses Jaro–Winkler against verified identity claims.
  Nearby activity counts other conversations with a mentioner, measuring distance
  between start times. A shared endpoint indicates a device or line in common. Lines
  flagged as switchboards are excluded from candidate joins. Contacts and shared
  devices can point to colleagues. Similar names can belong to different people.
  These signals require a researcher to weigh the source evidence.

### Optional spelling cleanup

Reviewed the installed Splink 5.0.0 quickstart and public API docstrings. Its DuckDB
adapter can block distinct surface forms by initial character in an isolated memory
database. The public `deterministic_link` call returns spelling pairs. RapidFuzz compares
each proposed variant with the canonical spelling before hint grouping. A passing pair
can share a spelling group. The signals retain the original and normalized spelling and
the proposed group so a reviewer can inspect the change. This step generates no person
probabilities. Keep it off unless duplicate spellings warrant the additional memory.
Large groups sharing an initial can produce a quadratic number of pairs. The name
similarity search also compares all distinct group spellings with all identity claims.

## Settings

Set process variables with the prefix `ORGMAP_ENTITIES__`.

| Suffix | Default | Use |
|---|---:|---|
| `CONTACT_LIMIT` | 10 | Top contacts per account |
| `NEARBY_HOURS` | 48 | Hours before and after a reference |
| `NAME_SIMILARITY` | 0.60 | Minimum Jaro–Winkler score for candidate retrieval |
| `SPLINK_CLEANUP` | false | Enable optional spelling groups |
| `SPELLING_SIMILARITY` | 0.94 | Minimum RapidFuzz ratio as a fraction for spelling cleanup |

## Manual demo

Use the same authenticated test run as [phase 5](phase5.md), after graph and verification
have completed.

```sh
curl -fsS -H "$AUTH_HEADER" -X POST "$RUN_URL/stages/resolve?env=test"
```

Expect an accepted job. After it finishes, inspect the idle run workspace with DuckDB.

```sql
SELECT account_id, signals FROM account_evidence ORDER BY account_id LIMIT 5;
SELECT cluster_id, surface_text, signals FROM mention_candidates ORDER BY cluster_id LIMIT 5;
SELECT cluster_id, count(*) AS references_seen, count(DISTINCT surface_text) AS variants
FROM mentions GROUP BY cluster_id ORDER BY references_seen DESC, cluster_id LIMIT 10;
```

Choose a reference you can identify. Compare the source quote with the hints and check
whether the expected account appears among the candidates. Follow any identity claim ID
back to `claims` and `evidence`. Expect an empty candidate list if none of the retrieval
signals apply. Candidate quality and runtime on organization transcripts remain unmeasured.
