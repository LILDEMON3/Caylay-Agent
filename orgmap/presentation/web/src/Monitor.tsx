import { useState } from 'react'
import { request, useData } from './api'
import { date, Dialog, human, Icon, Json, Load, Status, Submit } from './common'
import { boardLimit, refreshMs, reportLimit, reports } from './constants'
import type { Finding, Round, Scope, Run, Usage } from './types'
import { TraceButton } from './Traces'

export function Monitor({ scope }: { scope: Scope }) {
  const { org, path, run, visit } = scope
  const [revision, reload] = useState(0)
  const record = useData<Run>(path, org, revision, refreshMs)
  const [tab, select] = useState('Progress')
  return (
    <div className="stack">
      <div className="between">
        <code>{run}</code>
        <div className="actions">
          <button className="icon" aria-label="Refresh" onClick={() => reload(revision + 1)}>
            <Icon name="refresh" />
          </button>
          <button className="primary" onClick={() => visit('tree')}>
            View tree <Icon name="arrow" />
          </button>
        </div>
      </div>
      <div className="actions tabs">
        {['Progress', 'Expansion', 'Usage', 'Run data'].map((n) => (
          <button key={n} aria-pressed={tab === n} onClick={() => select(n)}>
            {n}
          </button>
        ))}
      </div>
      {tab === 'Progress' && (
        <Load state={record}>
          {(data) => (
            <div className="stack">
              <div className="between heading">
                <Status value={data.status} />
                <span>{data.seeds.length} seeds</span>Created {date(data.created_at)}
                {data.finished_at && <span>Finished {date(data.finished_at)}</span>}
              </div>
              {data.status === 'paused' && (
                <button onClick={() => visit('board')}>
                  Inspect approval requests <Icon name="arrow" />
                </button>
              )}
              <h2>Stage activity</h2>
              {!data.stages.length && <p>No stages recorded.</p>}
              {data.stages.map((s) => (
                <div key={[s.job_id, s.stage, s.attempt].join('/')} className="between line">
                  <b>{human(s.stage)}</b>
                  <Status value={s.status} />
                  <small>
                    Attempt {s.attempt} · {date(s.updated_at)}
                  </small>
                </div>
              ))}
              <h2>Jobs</h2>
              {!data.jobs.length && <p>No jobs scheduled.</p>}
              {data.jobs.map((j) => (
                <article key={j.job_id} className="line">
                  <div className="between">
                    <strong>{human(j.kind)}</strong>
                    <Status value={j.status} />
                    <small>
                      {j.attempts} of {j.max_attempts} attempts
                    </small>
                  </div>
                  {j.error_code && <p className="error">{j.error_code}</p>}
                  <Json title={j.job_id} data={j} />
                  {j.trace_id && <TraceButton scope={scope} id={j.trace_id} />}
                </article>
              ))}
              <Json title="Complete run record" data={data} />
            </div>
          )}
        </Load>
      )}
      {tab === 'Expansion' && <Expansion key={revision} scope={scope} />}
      {tab === 'Usage' && <Spend key={revision} scope={scope} />}
      {tab === 'Run data' && (
        <>
          <Load state={record}>
            {(r) => (
              <div className="stack">
                <Json title="Seed accounts" data={r.seeds} />
                <Json title="Parameters" data={r.params} />
                <Json title="Version pins" data={r.versions} />
              </div>
            )}
          </Load>
          <Reports key={revision} scope={scope} />
        </>
      )}
    </div>
  )
}
function Reports({ scope: { path, org } }: { scope: Scope }) {
  const [report, select] = useState<string>(reports[0][0]),
    [offset, move] = useState(0)
  const paged = ['sync/status', 'query-batches', 'accounts', 'extraction-queue'].includes(report)
  const state = useData<unknown>(
    path + '/' + report + (paged ? '?offset=' + offset + '&limit=' + reportLimit : ''),
    org,
  )
  return (
    <>
      <select
        aria-label="Report"
        value={report}
        onChange={(e) => {
          select(e.target.value)
          move(0)
        }}
      >
        {reports.map(([id, name]) => (
          <option key={id} value={id}>
            {name}
          </option>
        ))}
      </select>
      <Load state={state}>
        {(data) => (
          <>
            <pre>{JSON.stringify(data, null, 2)}</pre>
            {paged && (
              <Pagination
                {...{ offset, move }}
                limit={reportLimit}
                count={
                  Array.isArray(data)
                    ? data.length
                    : (data as { checkpoints: unknown[] }).checkpoints.length
                }
              />
            )}
          </>
        )}
      </Load>
    </>
  )
}
function Pagination({
  offset,
  move,
  count,
  limit,
}: {
  offset: number
  move: (n: number) => void
  count: number
  limit: number
}) {
  return (
    <div className="pager">
      {offset > 0 && <button onClick={() => move(offset - limit)}>Previous</button>}
      {count === limit && <button onClick={() => move(offset + limit)}>Next</button>}
    </div>
  )
}
function Expansion({ scope: { path, org } }: { scope: Scope }) {
  const state = useData<{ rows: Round[] }>(path + '/expansion-rounds', org)
  return (
    <Load state={state}>
      {({ rows }) =>
        rows.length ? (
          rows.map((r) => (
            <article key={r.round} className="line stack">
              <div className="between">
                <h2>Round {r.round}</h2>
                <Status value={r.stop_reason || 'completed'} />
              </div>
              <p>
                {r.accepted.length} selected · {Object.keys(r.rejected).length} rejected · Drift{' '}
                {r.drift_metric} · Boundary {r.boundary_score ?? '—'}
              </p>
              <Json title="Candidates and decisions" data={r} />
            </article>
          ))
        ) : (
          <p>No expansion rounds recorded.</p>
        )
      }
    </Load>
  )
}
function Spend({ scope: { path, org } }: { scope: Scope }) {
  const state = useData<Usage[]>(path + '/llm-usage', org)
  return (
    <Load state={state}>
      {(rows) =>
        rows.length ? (
          <>
            <small>Known model costs</small>
            <h2 className="metric">
              ${rows.reduce((sum, row) => sum + Number(row.known_cost ?? 0), 0).toFixed(4)}
            </h2>
            <p>{rows.reduce((sum, row) => sum + row.unpriced_calls, 0)} calls without pricing</p>
            {rows.map((r, i) => (
              <article className="line" key={i}>
                <div className="between">
                  <b>
                    {r.purpose} · {r.model}
                  </b>
                  <span>{r.known_cost ?? 'Unpriced'}</span>
                </div>
                <p>
                  {r.calls} calls · {r.errors} errors · {r.input_tokens ?? '—'} input /{' '}
                  {r.output_tokens ?? '—'} output tokens
                </p>
                <Json data={r} />
              </article>
            ))}
          </>
        ) : (
          <p>No model calls recorded.</p>
        )
      }
    </Load>
  )
}
function Approval({ scope, thread }: { scope: Scope; thread: string }) {
  const [decision, choose] = useState('')
  const [sent, done] = useState(false)
  if (sent) return <p role="status">Decision queued. Check the run monitor for progress.</p>
  return (
    <div className="actions">
      <button onClick={() => choose('approve')}>Approve</button>
      <button onClick={() => choose('reject')}>Reject</button>
      {decision && (
        <Dialog title="Resume research?" close={() => choose('')}>
          <p>
            Confirm {decision} for {thread}. Resuming work may incur provider costs.
          </p>
          <Submit
            action={async () => {
              await request(scope.path + '/stages/research', scope.org.key, {
                research_thread: thread,
                research_decision: decision,
              })
              done(true)
            }}
          >
            <button className="primary">Confirm {decision}</button>
          </Submit>
        </Dialog>
      )}
    </div>
  )
}
function ticket(body: string): string | undefined {
  try {
    const value = JSON.parse(body).research_thread
    return typeof value === 'string' ? value : undefined
  } catch {
    return
  }
}
export function Board({ scope }: { scope: Scope }) {
  const [offset, move] = useState(0),
    [kind, filter] = useState('')
  const { org, path } = scope
  const state = useData<{ rows: Finding[] }>(
    path + '/board?offset=' + offset + (kind ? '&kind=' + kind : ''),
    org,
  )
  const run = useData<Run>(path, org)
  return (
    <div className="stack">
      <div className="actions">
        <button
          aria-pressed={!kind}
          onClick={() => {
            move(0)
            filter('')
          }}
        >
          All messages
        </button>
        <button
          aria-pressed={!!kind}
          onClick={() => {
            move(0)
            filter('approval')
          }}
        >
          Approval requests
        </button>
      </div>
      <Load state={state}>
        {({ rows }) => (
          <>
            {!rows.length && <p>No messages on this page.</p>}
            {rows.map((item) => {
              const thread = item.pending && ticket(item.body)
              return (
                <article className="line stack" key={item.finding_id}>
                  <div className="between">
                    <b>
                      {item.author} · {human(item.kind)}
                    </b>
                    <small>{date(item.created_at)}</small>
                  </div>
                  {item.person_id && <code>{item.person_id}</code>}
                  <p className="message">{item.body}</p>
                  <Json title="Message details" data={item} />
                  {thread && run.data?.status === 'paused' && (
                    <Approval scope={scope} thread={thread} />
                  )}
                </article>
              )
            })}
            <Pagination {...{ offset, move }} count={rows.length} limit={boardLimit} />
          </>
        )}
      </Load>
    </div>
  )
}
