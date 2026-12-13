import { useState } from 'react'
import { useData } from './api'
import { human, Icon, Json, Load, Status } from './common'
import { evidenceSearchLimit, evidenceSets, reportLimit } from './constants'
import { Pagination } from './Monitor'
import { Conversation, SourceQuote } from './Person'
import type { Citation, ReviewScope, Scope } from './types'

type Dataset = keyof typeof evidenceSets
type Entry = Record<string, unknown>
type Page = { rows: Entry[]; recorded?: boolean; snapshot_id?: string }
type Group = {
  cluster_id: string
  person_id: string | null
  account_rounds: Record<string, number | null>
  references: (Citation & { surface_text: string; mention_id: string })[]
  evidence: Citation[]
  reasoning: string | null
}

function Mention({ group, inspect }: { group: Group; inspect?: (id: string) => void }) {
  const accounts = Object.entries(group.account_rounds)
  const id = group.person_id
  const names = [...new Set(group.references.map((r) => r.surface_text))]
  return (
    <article className="evidence-card stack">
      <div className="between">
        <h3 dir="auto">{names.join(' · ')}</h3>
        <strong>
          {group.references.length} verified{' '}
          {group.references.length === 1 ? 'mention' : 'mentions'}
        </strong>
      </div>
      <div className="actions">
        {id && inspect ? (
          <button className="link" onClick={() => inspect(id)}>
            Open person · {id}
          </button>
        ) : (
          <code>{id ?? 'Unresolved identity'}</code>
        )}
        {id && !accounts.length && <small>Shadow person · no account</small>}
        {accounts.map(([account, round]) => (
          <b key={account} className="evidence-tag">
            {round === null
              ? 'Known contact'
              : round === 0
                ? 'Input batch'
                : 'Expansion round ' + round}
            {' · '}
            {account}
          </b>
        ))}
      </div>
      {group.reasoning && <p dir="auto">{group.reasoning}</p>}
      {group.evidence.map((quote, i) => (
        <blockquote key={i}>
          <strong>Identity evidence</strong>
          <SourceQuote citation={quote} />
        </blockquote>
      ))}
      <details>
        <summary>All mention quotes · {group.references.length}</summary>
        {group.references.map((ref) => (
          <blockquote key={ref.mention_id}>
            <strong>{ref.surface_text}</strong>
            <SourceQuote citation={ref} />
          </blockquote>
        ))}
      </details>
      <small>Group · {group.cluster_id}</small>
    </article>
  )
}

function unpack(value: unknown): unknown {
  if (typeof value !== 'string') return value
  try {
    return JSON.parse(value)
  } catch {
    return value
  }
}

function RecordCard({ scope, row, dataset }: { scope: Scope; row: Entry; dataset: Dataset }) {
  const fields = Object.fromEntries(
    Object.entries(row).map(([key, value]) => [
      key,
      [
        'assignment',
        'evidence',
        'report',
        'signals',
        'hints',
        'result',
        'proposed_evidence',
      ].includes(key)
        ? unpack(value)
        : value,
    ]),
  )
  const values = (...keys: string[]) =>
    keys
      .map((key) => fields[key])
      .filter((x) => typeof x === 'string' || typeof x === 'number')
      .join(' · ')
  const heading =
    values(
      'kind',
      'question',
      'type',
      'decision',
      'tool',
      'purpose',
      'act',
      'surface_text',
      'layer',
    ) || evidenceSets[dataset]
  const context = values(
    'author',
    'person_id',
    'subject',
    'object',
    'target',
    'account_id',
    'speaker_account',
    'src',
    'dst',
    'community',
    'agent_id',
    'origin',
  )
  const body = values(
    'value',
    'body',
    'text',
    'quote',
    'reasoning',
    'note',
    'reject_reason',
    'error',
  )
  const badges = values('grade', 'strength', 'confidence', 'checker_result', 'outcome')
  const conversation = fields.conversation_id
  return (
    <article className="evidence-card stack">
      <div className="between">
        <h3>{human(heading)}</h3>
        {typeof fields.status === 'string' && <Status value={fields.status} />}
      </div>
      {context && <code>{context}</code>}
      {badges && <b>{human(badges)}</b>}
      {body && (
        <p className="message" dir="auto">
          {body}
        </p>
      )}
      {Array.isArray(fields.evidence) &&
        fields.evidence.map((quote, i) => (
          <blockquote key={i}>
            <SourceQuote citation={quote} />
          </blockquote>
        ))}
      {fields.report != null && <Json title="Investigation report" data={fields.report} />}
      {typeof conversation === 'string' && (
        <div className="actions">
          <small>
            Conversation {conversation} {values('msg_id', 'started_at', 'start_offset_s')}
          </small>
          <Conversation scope={scope} id={conversation} />
        </div>
      )}
      <Json title="All fields and identifiers" data={fields} />
    </article>
  )
}

function Records({
  scope,
  dataset,
  review,
}: {
  scope: Scope
  dataset: Dataset
  review?: ReviewScope
}) {
  const [term, search] = useState('')
  const [draft, edit] = useState('')
  const [offset, move] = useState(0)
  const [revision, refresh] = useState(0)
  const [pinned, pin] = useState(review?.tree.snapshot_id)
  const saved = dataset === 'saved'
  const query = new URLSearchParams({ offset: String(offset), q: term })
  if (saved && pinned) query.set('snapshot_id', pinned)
  const path = scope.path + (saved ? '/mentions' : '/evidence/' + dataset)
  const state = useData<Page>(path + '?' + query, scope.org, revision)
  return (
    <div className="stack">
      <form
        className="actions evidence-filter"
        onSubmit={(e) => {
          e.preventDefault()
          move(0)
          search(draft.trim())
          if (saved && state.data?.snapshot_id) pin(state.data.snapshot_id)
        }}
      >
        <label className="search">
          <Icon name="search" />
          <input
            type="search"
            value={draft}
            maxLength={evidenceSearchLimit}
            placeholder="Search names, IDs or text"
            aria-label="Search records"
            onChange={(e) => edit(e.target.value)}
          />
        </label>
        <button className="primary">Search</button>
        <button
          type="button"
          onClick={() => {
            edit('')
            search('')
            move(0)
            pin(review?.tree.snapshot_id)
            refresh(revision + 1)
          }}
        >
          <Icon name="refresh" />
          Reset
        </button>
      </form>
      <Load state={state}>
        {({ rows, snapshot_id, recorded }) => (
          <>
            {snapshot_id && <small>Revision · {snapshot_id}</small>}
            {recorded === false ? (
              <p>This revision predates the saved mention table.</p>
            ) : !rows.length ? (
              <p>No matching records on this page.</p>
            ) : (
              <small>
                Records {offset + 1}–{offset + rows.length} {term && 'matching “' + term + '”'}
              </small>
            )}
            {rows.map((row, i) =>
              saved ? (
                <Mention
                  key={String(row.cluster_id)}
                  group={row as Group}
                  inspect={review?.inspect}
                />
              ) : (
                <RecordCard key={path + query + revision + i} {...{ row, scope, dataset }} />
              ),
            )}
            <Pagination
              offset={offset}
              move={(n) => {
                pin(snapshot_id)
                move(n)
              }}
              count={rows.length}
              limit={reportLimit}
            />
          </>
        )}
      </Load>
    </div>
  )
}

export function SavedMentions({ scope }: { scope: ReviewScope }) {
  const [open, show] = useState(false)
  return (
    <details className="evidence-card" onToggle={(e) => show(e.currentTarget.open)}>
      <summary>Published mentions and account matches</summary>
      {open && <Records scope={scope} review={scope} dataset="saved" />}
    </details>
  )
}

export function Evidence({ scope }: { scope: Scope }) {
  const [dataset, choose] = useState<Dataset>('claims')
  return (
    <div className="stack">
      <div className="between">
        <select
          aria-label="Research records"
          value={dataset}
          onChange={(e) => choose(e.target.value as Dataset)}
        >
          {Object.entries(evidenceSets).map(([id, label]) => (
            <option key={id} value={id}>
              {label}
            </option>
          ))}
        </select>
        <button className="link" onClick={() => scope.visit('board')}>
          Message board <Icon name="right" />
        </button>
      </div>
      <p>
        {dataset === 'saved'
          ? 'Published mentions stay available after workspace cleanup.'
          : 'Working records are available after their stage runs and until workspace cleanup.'}
        {dataset === 'candidates' && ' Candidate matches are suggestions awaiting identity review.'}
      </p>
      <Records key={dataset} {...{ scope, dataset }} />
    </div>
  )
}
