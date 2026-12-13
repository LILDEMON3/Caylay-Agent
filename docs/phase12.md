# Phase 12 · Cornucopia Console

![Cornucopia showing the test environment before selecting an organization](images/cornucopia.png)

[Mobile view](images/cornucopia-mobile.png) · [Source](../orgmap/presentation/web) · [API](API.md)

## Run locally

Start the [existing API and registry](API.md) on port 3010. In a second terminal
with Node 24, run the following from the repository root.

```sh
cd orgmap/presentation/web
npm ci
npm run build
node --env-file=test.env.example server.mjs
```

Open http://127.0.0.1:3000. **Test environment** should appear at the top
and **Connected** in the sidebar once the API and registry are available.
This health check works even with no registered organizations. Use the help
icon for backend details. Source changes require a build and server restart.

## Serve test and production independently

Build once. The same files run in both processes. The API address is the
base URL **before** `/api/v1`, optionally including a gateway path prefix.
Use the hostname of the GSLB in production so it selects the backend leg.

| Setting | Test process | Production process |
| --- | --- | --- |
| `UI_ENV` | `test` by default | `prod` |
| `BACKEND_URL` | Defaults to `http://127.0.0.1:3010` | Required HTTPS GSLB base URL |
| `UI_PORT` | Defaults to 3000 | Use 3001 when sharing a host with test |
| `UI_HOST` | Defaults to loopback | Use `0.0.0.0` inside the pod |

Copy `prod.env.example` to `prod.env` in the web directory. Replace the
reserved invalid hostname with your GSLB address. Start a second process.

```sh
node --env-file=prod.env server.mjs
```

Use separate origins and HTTPS routes for the two consoles. Each server
rejects a conflicting environment query before forwarding a request. It
streams responses, sends no cookies upstream and never follows redirects.
Use the final origin and install any internal CA via `NODE_EXTRA_CA_CERTS`.
The browser sees the environment and backend host. Restrict both the console and
the API to your authorized infrastructure. See [HTTP access](CONFIG.md#http-access)
for identity forwarding and deployment pinning.

For OpenShift, build the UI image from the web directory.

```sh
docker build -t cornucopia-console:12 .
```

Run the image in two independent Deployments. Set the variables above
through each Deployment's environment, using a reachable test service DNS
name in the test pod. Both can listen on port 3000 inside separate pods.
The non-root process needs no database volume, sticky session or writable
application directory. Use `/healthz` for process health and
`/api/v1/health` for end-to-end API and registry availability. The
existing PostgreSQL and worker deployment stays independent.

## Manual reviewer walkthrough

1. Register and activate an existing organization with the [operator CLI](ORGANIZATIONS.md).
   Choose **Select organization** and search by name or ID. Switching clears
   the selected run. **New run** accepts real seed IDs and two worker source
   references. Check the target environment before starting a pipeline.
2. Search by the start of a run UUID or filter by status. The list returns
   30 summaries per page. The last row's ID anchors the next page so a new
   run arriving above it does not shift the page.
3. Open a run. **Progress** refreshes every 15 seconds. Review jobs and
   stages. **Expansion** shows selected and rejected accounts with reasons.
   **Usage** separates known costs and unpriced calls. **Run data** exposes
   parameters, version pins, sources, checkpoints and inspection reports.
   If paused, inspect the request on **Message board** before resuming
   research. Confirmation can resume paid work.
4. Inspect **Organization tree**. The color shows membership confidence.
   **Download report · HTML** saves the six-column table and chart together.
   **Chart · SVG** saves the image on its own. Both use the displayed revision.
   The test and prod consoles keep the same environment binding for downloads.
   [Check a quoted conclusion](phase9.md#manual-review-with-real-data).
   Dashed cards identify shadows. Partial means at least one linked
   account was partially observed. A legacy revision may lack coverage.
   Above-unit and unplaced groups are explicit. Use **List** or search for
   people outside the visible chart. **Flags** opens the affected cards.
5. Open a person and inspect each decision, quote and surrounding transcript.
   **Open conversation** retrieves session metadata and the prepared transcript.
   **View trace** opens the corresponding Opik span tree in the console.
   Saved quotes remain after the intermediate workspace expires. Surrounding
   messages, agent notes, expansion history and usage may then be unavailable.
6. Rate a node, reporting edge, quote or verdict using the displayed rubric.
   A missing person can be reported by ID. In **Seed changes**, Accept and
   Reject record agreement or disagreement with the membership verdict.
   To change membership, choose **Correct** on the relation to unit, use the
   pinned catalog, supply a reason and select verified evidence. You can
   include evidence from another person on the same revision. A successful
   edit publishes a new snapshot. If another reviewer published first,
   refresh and review their changes before resubmitting. **Ratings** shows
   the current score and historical votes.
7. In **Versions**, create drafts in test. Inspect the parent diff before
   promotion. In production, enter the kind, name and active test version
   ID from test. Check the current and proposed IDs in the confirmation.
   Only retired versions can be rolled back to. The existing promotion
   gate and expected active ID checks apply. Production version changes
   stay disabled unless operators explicitly enable them.

## Implementation and verification

The UI uses only HTTP. Infrastructure controls access to both services.
The UI proxy pins the environment. Set `ORGMAP_API_ENV` on each API
deployment to enforce the same boundary for direct clients. PostgreSQL supplies run summaries and published revisions.
DuckDB supplies temporary observations at assembly time and read-only
board and expansion queries. There is no new schema migration.

To enable traces, configure `ORGMAP_TRACING__PROVIDER=opik`,
`ORGMAP_TRACING__URL` and the same `ORGMAP_TRACING__PROJECT` for API and
workers. The REST reader checks organization, environment and run metadata
and returns timing, usage and cost without provider inputs and outputs.
Missing pricing or usage stays unavailable. A disabled reader returns 503.

The local checks covered reproducible installation and compilation,
desktop and mobile layout, API health, keyless organization listing, environment
isolation, and SQL against empty PostgreSQL and DuckDB schemas. The local
registry had no organizations. No sample data was loaded. Real run
review, live Opik, production routing and the separate image build still
need verification in a provisioned environment.

## Evidence and mentions

Open an organization and a real run, then choose **Evidence**. Use the
dataset menu, search and page controls. **All fields and identifiers** shows
the full record. The Message board still handles pending approvals.

1. In **Claims and grades**, inspect the status, grade, strength, rejection
   reason and aligned quotes. Compare the proposed evidence under **Raw
   claims**. Open the conversation to check context while it is available.
2. Search the same ID in **Findings**, **Verdicts**, **Work queue** and
   **Subagent investigations**. Inspect assignment, report and tool details.
   A finding or proposed claim can be wrong. Only accepted decisions enter
   the published person facts.
3. Compare **Live mentions** with **Candidate matches** and **Identity
   decisions**. Similarity is a suggestion. An account match needs an
   evidence-backed link. Inspect speaker, timing and message IDs.
4. Switch to **Published mentions** or open **Organization tree → Published
   mentions and account matches**. Check the count and expand all quotes.
   In the tree view, open the linked person and compare with the report
   downloaded for that revision. Confirm an unresolved name has no invented
   account. The table includes single mentions as well as repeated ones.
5. After normal cleanup, check that published mentions and the HTML report
   still open. Working records, including rejected claims and findings, can
   expire. The console cannot backfill earlier revisions from deleted inputs.

[API reads](API.md#browse-run-evidence) · [Deployment](DEPLOYMENT.md)
