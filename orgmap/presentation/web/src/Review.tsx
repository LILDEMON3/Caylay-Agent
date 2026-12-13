import { useState } from 'react'
import { api } from './constants'
import { useData } from './api'
import { human, Icon, Load, Status } from './common'
import { SavedMentions } from './Evidence'
import { OrganizationTree } from './Tree'
import { Rate } from './Ratings'
import { PersonDrawer, Quote } from './Person'
import type { Change, Flag, Page, ReviewScope, Scope, Tree } from './types'

function Missing({ scope }: { scope: ReviewScope }) {
  const [id, identify] = useState('')
  return (
    <details>
      <summary>Report a missing member</summary>
      <div className="actions line">
        <input
          aria-label="Missing person ID"
          placeholder="Person ID"
          value={id}
          onChange={(e) => identify(e.target.value)}
        />
        {id.trim() && <Rate key={id} scope={scope} target="missing_person" id={id.trim()} />}
      </div>
    </details>
  )
}

function Seeds({ scope }: { scope: ReviewScope }) {
  const groups: [string, Change[]][] = [
    ['Removed seeds', scope.tree.removed_seeds],
    ['Added members', scope.tree.added_members],
  ]
  return (
    <>
      {groups.map(([title, changes]) => (
        <section key={title} className="stack">
          <h2>
            {title} · {changes.length}
          </h2>
          {changes.map(({ person_id, verdict, expansion_round }) => (
            <article className="line stack" key={person_id}>
              <div className="between">
                <button className="link" onClick={() => scope.inspect(person_id)}>
                  {scope.people.get(person_id)?.fields.identity || person_id}
                </button>
                <Status value={verdict.confidence} />
              </div>
              <p>
                {human(verdict.value)} ·{' '}
                {expansion_round == null ? 'Not queried' : 'Round ' + expansion_round}
              </p>
              <p>{verdict.reasoning}</p>
              {verdict.evidence.map((e, i) => (
                <Quote scope={scope} key={i} citation={e} />
              ))}
              <Rate scope={scope} target="verdict" id={verdict.verdict_id} seed />
            </article>
          ))}
        </section>
      ))}
      <h2>Unresolved seeds · {scope.tree.unresolved_seeds.length}</h2>
      {scope.tree.unresolved_seeds.map((p) => (
        <button className="link" key={p} onClick={() => scope.inspect(p)}>
          {p}
        </button>
      ))}
    </>
  )
}
function Flags({ scope }: { scope: ReviewScope }) {
  const flags = useData<Flag[]>(
    scope.path + '/flags?snapshot_id=' + scope.tree.snapshot_id,
    scope.org,
  )
  const [reason, select] = useState('')
  return (
    <Load state={flags}>
      {(rows) =>
        rows.length ? (
          <>
            <select
              aria-label="Filter flags"
              value={reason}
              onChange={(e) => select(e.target.value)}
            >
              <option value="">All flags · {rows.length}</option>
              {Array.from(new Set(rows.map((r) => r.reason))).map((r) => (
                <option key={r} value={r}>
                  {human(r)}
                </option>
              ))}
            </select>
            {rows
              .filter((f) => !reason || f.reason === reason)
              .map((f, i) => (
                <article key={i} className="between line">
                  <div>
                    <b>{human(f.reason)}</b>
                    <p>
                      {human(f.question)} {f.detail}
                    </p>
                  </div>
                  <button onClick={() => scope.inspect(f.person_id)}>
                    {f.person_id}
                    <Icon name="right" />
                  </button>
                </article>
              ))}
          </>
        ) : (
          <p>No flags for this revision.</p>
        )
      }
    </Load>
  )
}
export function Review({ scope, page }: { scope: Scope; page: Page }) {
  const [person, inspect] = useState(''),
    [revision, reload] = useState(0),
    [notice, note] = useState('')
  const tree = useData<Tree>(scope.path + '/tree', scope.org, revision)
  function updated() {
    inspect('')
    note('Correction published.')
    reload((n) => n + 1)
  }
  return (
    <div className="stack">
      <div className="between">
        <code>{scope.run}</code>
        <button
          onClick={() => {
            note('')
            reload(revision + 1)
          }}
        >
          <Icon name="refresh" />
          Refresh
        </button>
      </div>
      {notice && <p role="status">{notice}</p>}
      <Load state={tree}>
        {(data) => {
          const base = api + scope.path
          const revisionQuery = '?snapshot_id=' + data.snapshot_id
          const all = [
            ...data.nodes,
            ...data.above,
            ...Object.values(data.other_units).flat(),
            ...data.service,
            ...data.external,
          ]
          const review = {
            ...scope,
            tree: data,
            people: new Map(all.map((p) => [p.id, p])),
            inspect,
            updated,
          }
          return (
            <div className="stack" key={data.snapshot_id}>
              <div className="between downloads">
                <div>
                  <strong>Organization report</strong>
                  <small>People, supporting quotes and reporting lines</small>
                </div>
                <div className="actions">
                  <a href={base + '/report' + revisionQuery} download>Download report · HTML</a>
                  <a href={base + '/graph.svg' + revisionQuery} download>Chart · SVG</a>
                </div>
              </div>
              {page === 'tree' ? (
                <>
                  <OrganizationTree scope={review} />
                  <SavedMentions scope={review} />
                </>
              ) : page === 'flags' ? (
                <Flags scope={review} />
              ) : (
                <Seeds scope={review} />
              )}
              <Missing scope={review} />
              <small>Revision · {data.snapshot_id}</small>
              {person && (
                <PersonDrawer key={person} scope={review} id={person} close={() => inspect('')} />
              )}
            </div>
          )
        }}
      </Load>
    </div>
  )
}
