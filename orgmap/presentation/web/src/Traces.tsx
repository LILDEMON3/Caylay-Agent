import { useState } from 'react'
import { date, Dialog, Icon, Json, Load } from './common'
import { useData } from './api'
import type { Scope, Operation, TracePage } from './types'
export function TraceButton({ scope, id }: { scope: Scope; id: string }) {
  const [open, show] = useState(false)
  return (
    <>
      <button className="link" onClick={() => show(true)}>
        View trace
      </button>
      {open && (
        <Dialog drawer title="Research trace" close={() => show(false)}>
          <TraceDetail scope={scope} id={id} />
        </Dialog>
      )}
    </>
  )
}
function Stats({ op }: { op: Operation }) {
  const tokens =
    op.usage?.total_tokens ??
    (op.usage ? (op.usage.prompt_tokens ?? 0) + (op.usage.completion_tokens ?? 0) : null)
  return (
    <div>
      <b>{op.name}</b>
      <br />
      <small>
        {op.duration == null ? '—' : op.duration.toFixed(1) + ' ms'} · {tokens ?? '—'} tokens ·{' '}
        {op.total_estimated_cost == null
          ? 'Cost unavailable'
          : '$' + op.total_estimated_cost.toFixed(5)}
      </small>
    </div>
  )
}
export function Traces({ scope }: { scope: Scope }) {
  const [page, move] = useState(1)
  const state = useData<TracePage>(scope.path + '/traces?page=' + page, scope.org)
  return (
    <Load state={state}>
      {(data) => (
        <div className="stack">
          {!data.items.length && <p>No traces found for this run.</p>}
          {data.items.map((t) => (
            <div key={t.id} className="between line">
              <Stats op={t} />
              <small>{date(t.start_time)}</small>
              <TraceButton scope={scope} id={t.id} />
            </div>
          ))}
          <div className="pager">
            {page > 1 && <button onClick={() => move(page - 1)}>Previous</button>}
            {data.next_page && <button onClick={() => move(data.next_page!)}>Next</button>}
          </div>
        </div>
      )}
    </Load>
  )
}
function SpanTree({ items }: { items: Operation[] }) {
  const nodes = new Map(items.map((s) => [s.id, s]))
  const groups = new Map<string, Operation[]>()
  for (const item of nodes.values()) {
    const parent = item.parent_span_id && nodes.has(item.parent_span_id) ? item.parent_span_id : ''
    if (!groups.has(parent)) groups.set(parent, [])
    groups.get(parent)!.push(item)
  }
  const branch = (parent: string): React.ReactNode =>
    groups.get(parent)?.map((s) => (
      <div key={s.id} className="branch">
        <Stats op={s} />
        <Json title={s.type || 'Span details'} data={s} />
        {branch(s.id)}
      </div>
    ))
  return <div className="scroll">{branch('')}</div>
}
function TraceDetail({ id, scope }: { id: string; scope: Scope }) {
  const [page, move] = useState(1),
    [previous, keep] = useState<Operation[]>([])
  const state = useData<TracePage>(
    'traces/' +
      encodeURIComponent(id) +
      '?organization_id=' +
      encodeURIComponent(scope.org.organization_id) +
      '&run_id=' +
      scope.run +
      '&page=' +
      page,
    scope.org,
  )
  return (
    <Load state={state}>
      {(data) => (
        <div className="stack">
          <code>{id}</code>
          {data.root && <Stats op={data.root} />}
          <SpanTree items={[...previous, ...data.items]} />
          {data.next_page && (
            <button
              onClick={() => {
                keep([...previous, ...data.items])
                move(data.next_page!)
              }}
            >
              <Icon name="plus" />
              Load more spans
            </button>
          )}
        </div>
      )}
    </Load>
  )
}
