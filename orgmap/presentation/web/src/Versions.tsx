import { useState } from 'react'
import { orgPath, request, useData } from './api'
import { date, Dialog, Icon, Json, Load, Submit } from './common'
import { versionKinds } from './constants'
import type { Config, Organization, Version, VersionAction } from './types'

function Draft({ save }: { save: (body: object) => Promise<void> }) {
  const [kind, set] = useState(versionKinds[0]),
    [name, rename] = useState(''),
    [purpose, describe] = useState(''),
    [body, edit] = useState('')
  return (
    <Submit action={() => save({ kind, name, purpose, body })}>
      <label>
        Kind
        <select
          value={kind}
          onChange={(e) => {
            set(e.target.value)
            rename(e.target.value === 'catalog' ? 'organization' : '')
          }}
        >
          {versionKinds.map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
      </label>
      <label>
        Name
        <input required value={name} onChange={(e) => rename(e.target.value)} />
      </label>
      <label>
        Purpose
        <input required value={purpose} onChange={(e) => describe(e.target.value)} />
      </label>
      <label>
        Content
        <textarea rows={10} required value={body} onChange={(e) => edit(e.target.value)} />
      </label>
      <button className="primary">Create draft</button>
    </Submit>
  )
}
function Promote({ choose }: { choose: (v: VersionAction) => void }) {
  const [kind, set] = useState(versionKinds[0]),
    [name, rename] = useState(''),
    [id, identify] = useState('')
  return (
    <Submit
      action={async () =>
        choose({ kind, name: name.trim(), version_id: id.trim(), action: 'promote' })
      }
    >
      <p>
        Enter the active, tested version ID from the test console for this organization. The
        production API checks eligibility.
      </p>
      <label>
        Kind
        <select value={kind} onChange={(e) => set(e.target.value)}>
          {versionKinds.map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
      </label>
      <label>
        Name
        <input required value={name} onChange={(e) => rename(e.target.value)} />
      </label>
      <label>
        Test version ID
        <input
          required
          pattern="[0-9a-fA-F\-]{36}"
          value={id}
          onChange={(e) => identify(e.target.value)}
        />
      </label>
      <button>Review promotion</button>
    </Submit>
  )
}
function Detail({
  v,
  choose,
  prod,
}: {
  v: Version
  choose: (v: VersionAction) => void
  prod: boolean
}) {
  const rollback = v.status === 'retired'
  return (
    <article className="line stack">
      <div className="between">
        <h2>{v.name}</h2>
        <span className="label">
          {v.kind} · {v.status} {v.active ? '· Active' : ''}
        </span>
      </div>
      <div>
        {v.purpose}
        <br />
        <small>
          {v.created_by} · {v.created_at && date(v.created_at)}
        </small>
      </div>
      <code>{v.version_id}</code>
      <details>
        <summary>Compare with parent</summary>
        <pre>
          {v.diff
            ? v.diff.split('\n').map((s, i) => (
                <span
                  key={i}
                  className={s.startsWith('+') ? 'added' : s.startsWith('-') ? 'removed' : ''}
                >
                  {s + '\n'}
                </span>
              ))
            : 'No changes recorded.'}
        </pre>
      </details>
      <details>
        <summary>Content</summary>
        <pre>{v.body}</pre>
      </details>
      <Json title="Version details" data={v} />
      {!v.active && (rollback || !prod) && (
        <button onClick={() => choose({ ...v, action: rollback ? 'rollback' : 'promote' })}>
          {rollback ? 'Roll back to this version' : 'Promote to test'}
        </button>
      )}
    </article>
  )
}
export function Versions({ org, config }: { org: Organization; config: Config }) {
  const [selected, choose] = useState<VersionAction>(),
    [open, show] = useState(false),
    [stamp, reload] = useState(0),
    [kind, filter] = useState('')
  const path = orgPath(org) + '/versions'
  const state = useData<Version[]>(path, org, stamp)
  const prod = config.env === 'prod'
  function close() {
    choose(undefined)
    show(false)
  }
  async function send(url: string, body: object) {
    await request(url, org.key, body)
    close()
    reload((n) => n + 1)
  }
  const current = state.data?.find(
    (v) => v.kind === selected?.kind && v.name === selected?.name && v.active,
  )
  const title = prod ? 'Promote from test' : 'New draft'
  return (
    <div className="stack">
      <div className="between">
        <select value={kind} aria-label="Filter versions" onChange={(e) => filter(e.target.value)}>
          <option value="">All kinds</option>
          {versionKinds.map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
        <div className="actions">
          <button aria-label="Refresh versions" onClick={() => reload(stamp + 1)}>
            <Icon name="refresh" />
          </button>
          <button className="primary" disabled={!state.data} onClick={() => show(true)}>
            {title}
          </button>
        </div>
      </div>
      <Load state={state}>
        {(items) =>
          items.some((v) => !kind || v.kind === kind) ? (
            items
              .filter((v) => !kind || v.kind === kind)
              .map((v) => <Detail key={v.version_id} {...{ v, prod, choose }} />)
          ) : (
            <p>No versions recorded.</p>
          )
        }
      </Load>
      {open && !selected && (
        <Dialog title={title} close={close}>
          {prod ? <Promote choose={choose} /> : <Draft save={(data) => send(path, data)} />}
        </Dialog>
      )}
      {selected && (
        <Dialog
          title={selected.action === 'promote' ? 'Confirm promotion' : 'Confirm rollback'}
          close={close}
        >
          <p>
            Activate {selected.kind} / {selected.name} in <b>{prod ? 'production' : 'test'}</b>?
          </p>
          <p>
            Selected version
            <br />
            <code>{selected.version_id}</code>
          </p>
          <p>
            Current version
            <br />
            <code>{current?.version_id ?? 'None'}</code>
          </p>
          <Submit
            action={() =>
              send(
                [
                  path,
                  selected.kind,
                  encodeURIComponent(selected.version_id),
                  selected.action,
                ].join('/'),
                { expected_active: current?.version_id ?? null, expected_name: selected.name },
              )
            }
          >
            <button className="primary">Confirm {selected.action}</button>
          </Submit>
        </Dialog>
      )}
    </div>
  )
}
