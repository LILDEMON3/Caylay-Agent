import { useState } from 'react'
import { orgPath, request, useData } from './api'
import { date, Dialog, human, Json, Load, Submit } from './common'
import type { ReviewScope, Rating, Target, Scope } from './types'
export function Rate({
  scope,
  target,
  id,
  seed = false,
}: {
  scope: ReviewScope
  target: Target
  id: string
  seed?: boolean
}) {
  const [open, show] = useState(false),
    [choice, set] = useState(''),
    [saved, record] = useState(''),
    [comment, write] = useState('')
  const options = useData<Record<string, Record<string, string>>>(
    open ? orgPath(scope.org) + '/rubric' : undefined,
    scope.org,
  )
  function begin(label: string) {
    set(label)
    show(true)
  }
  return (
    <div className="actions">
      {seed ? (
        <>
          <button onClick={() => begin('agree')}>Accept</button>
          <button onClick={() => begin('disagree')}>Reject</button>
        </>
      ) : (
        <button onClick={() => begin('')}>Rate {human(target)}</button>
      )}
      {saved && <small role="status">Saved · {human(saved)}</small>}
      {open && (
        <Dialog
          title={seed ? 'Review membership change' : 'Rate ' + human(target)}
          close={() => show(false)}
        >
          {seed && (
            <p>
              Accept records agreement. Reject records disagreement. To change membership, open the
              person and correct their relation to the unit.
            </p>
          )}
          <Load state={options}>
            {(rubric) => (
              <Submit
                action={async () => {
                  await request(scope.path + '/ratings', scope.org.key, {
                    target_type: target,
                    target_id: id,
                    label: choice,
                    comment,
                    snapshot_id: scope.tree.snapshot_id,
                  })
                  record(choice)
                  show(false)
                  write('')
                }}
              >
                {Object.entries(rubric[target]).map(([label, description]) => (
                  <label className="rubric" key={label}>
                    <input
                      name="vote"
                      type="radio"
                      required
                      checked={choice === label}
                      onChange={() => set(label)}
                    />
                    <span>
                      <b>{human(label)}</b>
                      <br />
                      <small>{description}</small>
                    </span>
                  </label>
                ))}
                <label>
                  Comment
                  <textarea value={comment} onChange={(e) => write(e.target.value)} />
                </label>
                <button className="primary">Save rating</button>
              </Submit>
            )}
          </Load>
        </Dialog>
      )}
    </div>
  )
}
export function Ratings({ scope }: { scope: Scope }) {
  const ratings = useData<Rating[]>(scope.path + '/ratings', scope.org)
  const score = useData<Record<string, number | null>>(scope.path + '/score', scope.org)
  const agreement = useData<object>(orgPath(scope.org) + '/agreement', scope.org)
  return (
    <div className="stack">
      <h2>Current scores</h2>
      <Load state={score}>
        {(data) => (
          <>
            <div className="cards">
              {Object.entries(data)
                .filter(([k]) => k !== 'counts')
                .map(([label, val]) => (
                  <div key={label} className="line">
                    <small>{human(label)}</small>
                    <h2>{val == null ? '—' : (100 * val).toFixed(1) + '%'}</h2>
                  </div>
                ))}
            </div>
            <Json title="Score details" data={data} />
          </>
        )}
      </Load>
      <Load state={agreement}>{(data) => <Json title="Organization agreement" data={data} />}</Load>
      <h2>Rating history</h2>
      <Load state={ratings}>
        {(items) =>
          items.length ? (
            items.map((r) => (
              <article className="line stack" key={r.rating_id}>
                <div className="between">
                  <b>
                    {human(r.target_type)} · {human(r.label)}
                  </b>
                  <small>{r.created_at && date(r.created_at)}</small>
                </div>
                <code>{r.target_id}</code>
                {r.comment && <p>{r.comment}</p>}
                <Json title={'Revision ' + r.snapshot_id} data={r} />
              </article>
            ))
          ) : (
            <p>No ratings recorded.</p>
          )
        }
      </Load>
    </div>
  )
}
