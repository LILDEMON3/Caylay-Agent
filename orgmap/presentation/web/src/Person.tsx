import { useState } from 'react'
import { request, useData } from './api'
import { Dialog, human, Json, Load, Status, Submit } from './common'
import { questions } from './constants'
import { Rate } from './Ratings'
import { TraceButton } from './Traces'
import { nameOf } from './Tree'
import type { Scope, ReviewScope, Card, Fact, Citation, Segment, Vocabulary } from './types'

export function Conversation({ scope, id }: { scope: Scope; id: string }) {
  const [open, show] = useState(false)
  const path = scope.path + '/sessions/' + encodeURIComponent(id)
  const session = useData<object>(open ? path : undefined, scope.org)
  const transcript = useData<{ rendered: string }>(
    open ? scope.path + '/rendered/' + encodeURIComponent(id) : undefined,
    scope.org,
  )
  return (
    <>
      <button className="link" onClick={() => show(true)}>
        Open conversation
      </button>
      {open && (
        <Dialog title="Conversation" drawer close={() => show(false)}>
          <code>{id}</code>
          <Load state={session}>{(data) => <Json data={data} title="Conversation details" />}</Load>
          <Load state={transcript}>{(data) => <p className="message">{data.rendered}</p>}</Load>
        </Dialog>
      )}
    </>
  )
}
export function SourceQuote({ citation }: { citation: Partial<Citation> }) {
  return (
    <>
      <div dir="auto">“{citation.quote}”</div>
      <small>
        Conversation {citation.conversation_id ?? 'unavailable'} · Message {citation.msg_id}
        {citation.speaker_account && ' · Speaker ' + citation.speaker_account}
        {citation.conversation_start &&
          (citation.start_offset_s == null
            ? ' · Conversation start ' + citation.conversation_start + ' (segment time unavailable)'
            : ' · Segment start ' +
              new Date(
                Date.parse(citation.conversation_start) + citation.start_offset_s * 1000,
              ).toISOString())}
      </small>
    </>
  )
}

export function Quote({ scope, citation }: { scope: ReviewScope; citation: Citation }) {
  const [open, toggle] = useState(false)
  const context = useData<Segment[]>(
    open ? scope.path + '/messages/' + encodeURIComponent(citation.msg_id) : undefined,
    scope.org,
  )
  return (
    <blockquote className="stack">
      <SourceQuote citation={citation} />
      <div className="actions">
        <button className="link" onClick={() => toggle(!open)}>
          {open ? 'Hide context' : 'Show context'}
        </button>
        <Rate scope={scope} id={citation.evidence_id} target="quote" />
      </div>
      {open && (
        <>
          <small>Transcript context is available while the run workspace is retained.</small>
          <Load state={context}>
            {(lines) =>
              lines.length ? (
                <>
                  {lines.map((s) => (
                    <div key={s.msg_id} className={s.msg_id === citation.msg_id ? 'cited' : ''}>
                      <b>{s.speaker_account || s.speaker_side}</b> {s.text}
                    </div>
                  ))}
                  <Conversation scope={scope} id={lines[0].conversation_id} />
                </>
              ) : (
                <p>No surrounding messages available.</p>
              )
            }
          </Load>
        </>
      )}
    </blockquote>
  )
}
function Correction({
  scope,
  card,
  question,
  close,
}: {
  scope: ReviewScope
  card: Card
  question: string
  close: () => void
}) {
  const [value, set] = useState(''),
    [reasoning, write] = useState(''),
    [selected, choose] = useState<string[]>([])
  const vocab = useData<Vocabulary | null>(scope.path + '/vocabulary', scope.org)
  const [source, pick] = useState('')
  const extra = useData<Card>(
    source
      ? scope.path +
          '/persons/' +
          encodeURIComponent(source) +
          '?snapshot_id=' +
          scope.tree.snapshot_id
      : undefined,
    scope.org,
  )
  const evidence = new Map(
    [...Object.values(card.facts), ...Object.values(extra.data?.facts ?? {})].flatMap((f) =>
      f.evidence.map((e) => [e.evidence_id, e] as const),
    ),
  )
  const managers = [...scope.people.values()].filter((p) => p.id !== card.person_id)
  return (
    <Dialog title={'Correct ' + human(question)} close={close}>
      <p>Choose the corrected value and cite verified evidence. Saving publishes a new revision.</p>
      <Submit
        action={async () => {
          await request(scope.path + '/corrections', {
            snapshot_id: scope.tree.snapshot_id,
            person_id: card.person_id,
            question,
            value,
            reasoning,
            evidence_ids: selected,
          })
          scope.updated()
        }}
      >
        {question === 'identity' ? (
          <label>
            Identity
            <input required value={value} onChange={(e) => set(e.target.value)} />
          </label>
        ) : question === 'manager' ? (
          <label>
            Manager
            <select value={value} required onChange={(e) => set(e.target.value)}>
              <option value="">Select a manager</option>
              {managers.map((p) => (
                <option key={p.id} value={p.id}>
                  {nameOf(p)} · {p.id}
                </option>
              ))}
            </select>
          </label>
        ) : (
          <Load state={vocab}>
            {(catalog) =>
              catalog ? (
                <label>
                  {human(question)}
                  <select required value={value} onChange={(e) => set(e.target.value)}>
                    <option value="">Select a value</option>
                    {catalog[question === 'works_on' ? 'topic' : question]?.map((o) => (
                      <option value={o.id} key={o.id}>
                        {o.label} · {o.id}
                      </option>
                    ))}
                  </select>
                </label>
              ) : (
                <p>No organization catalog is pinned to this run.</p>
              )
            }
          </Load>
        )}
        <label>
          Reason for change
          <textarea required value={reasoning} onChange={(e) => write(e.target.value)} />
        </label>
        <h3>Verified evidence</h3>
        <label>
          Include quotes from another person
          <select
            value={source}
            onChange={(e) => {
              pick(e.target.value)
              choose([])
            }}
          >
            <option value="">This person only</option>
            {managers.map((p) => (
              <option key={p.id} value={p.id}>
                {nameOf(p)} · {p.id}
              </option>
            ))}
          </select>
        </label>
        {source && (
          <small>
            Changing the source clears the selection.{' '}
            {extra.pending ? 'Loading quotes…' : extra.error}
          </small>
        )}
        {[...evidence.values()].map((e) => (
          <label key={e.evidence_id} className="rubric">
            <input
              type="checkbox"
              checked={selected.includes(e.evidence_id)}
              onChange={(ev) =>
                choose(
                  ev.target.checked
                    ? [...selected, e.evidence_id]
                    : selected.filter((id) => id !== e.evidence_id),
                )
              }
            />
            {e.quote}
          </label>
        ))}
        {!evidence.size && !extra.pending && (
          <p>No verified quotes available for this selection.</p>
        )}
        <button
          className="primary"
          disabled={!value.trim() || !selected.length || !reasoning.trim()}
        >
          Publish correction
        </button>
      </Submit>
    </Dialog>
  )
}
function Verdict({ scope, fact }: { scope: ReviewScope; fact: Fact }) {
  return (
    <>
      <div className="between">
        <strong>{fact.value}</strong>
        <Status value={fact.confidence} />
      </div>
      <p>{fact.reasoning}</p>
      <small>Source · {fact.source}</small>
      <div className="actions">
        <Rate scope={scope} id={fact.verdict_id} target="verdict" />
        {fact.trace_id && <TraceButton scope={scope} id={fact.trace_id} />}
      </div>
      {fact.evidence.map((citation, i) => (
        <Quote key={i} {...{ scope, citation }} />
      ))}
      <Json data={fact} title="Verdict details" />
    </>
  )
}
export function PersonDrawer({
  scope,
  id,
  close,
}: {
  scope: ReviewScope
  id: string
  close: () => void
}) {
  const [edit, set] = useState('')
  const state = useData<Card>(
    scope.path + '/persons/' + encodeURIComponent(id) + '?snapshot_id=' + scope.tree.snapshot_id,
    scope.org,
  )
  const p = scope.people.get(id)
  return (
    <Dialog drawer title={p ? nameOf(p) : id} close={close}>
      <Load state={state}>
        {(card) => (
          <div className="stack">
            <code>{id}</code>
            <div className="actions">
              <Rate scope={scope} target="node" id={id} />
              {p?.parentId && (
                <>
                  <button className="link" onClick={() => scope.inspect(p.parentId!)}>
                    Reports to {scope.people.get(p.parentId)?.fields.identity || p.parentId}
                  </button>
                  <Rate scope={scope} target="edge" id={id} />
                </>
              )}
            </div>
            {p?.links.map((link) => (
              <button key={link} className="link" onClick={() => scope.inspect(link)}>
                Related · {link}
              </button>
            ))}
            {card.unresolved.length > 0 && (
              <p>Unresolved · {card.unresolved.map(human).join(', ')}</p>
            )}
            {Array.from(new Set([...questions, ...Object.keys(card.facts)])).map((q) => (
              <section key={q} className="stack line">
                <div className="between">
                  <h3>{human(q)}</h3>
                  {questions.includes(q) && (
                    <button className="link" onClick={() => set(q)}>
                      Correct
                    </button>
                  )}
                </div>
                {card.facts[q] ? (
                  <Verdict scope={scope} fact={card.facts[q]} />
                ) : (
                  <small>No verdict</small>
                )}
              </section>
            ))}
            {edit && <Correction {...{ scope, card, question: edit, close: () => set('') }} />}
          </div>
        )}
      </Load>
    </Dialog>
  )
}
