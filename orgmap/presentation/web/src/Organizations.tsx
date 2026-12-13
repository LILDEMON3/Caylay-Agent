import { useState } from 'react'
import { request } from './api'
import { Dialog, Icon, Submit } from './common'
import { ConnectPrompt } from './History'
import type { Config, Organization } from './types'
export function Connect({
  config,
  save,
  close,
}: {
  config: Config
  save: (o: Organization) => void
  close: () => void
}) {
  const [key, set] = useState('')
  return (
    <Dialog close={close} title="Connect organization">
      <p>
        Use the API key for an existing organization in{' '}
        {config.env === 'test' ? 'test' : 'production'}. This tab keeps the key in memory until you
        disconnect or reload.
      </p>
      <Submit
        action={async () => {
          const label = await request<Omit<Organization, 'key'>>('organization', key.trim())
          save({ ...label, key: key.trim() })
        }}
      >
        <label>
          Organization API key
          <input
            type="password"
            autoComplete="off"
            autoFocus
            required
            value={key}
            onChange={(e) => set(e.target.value)}
          />
        </label>
        <small>Backend · {config.backend}</small>
        <button className="primary" disabled={!key.trim()}>
          <Icon name="key" />
          Connect
        </button>
      </Submit>
    </Dialog>
  )
}
export function Organizations({
  list,
  select,
  remove,
  connect,
}: {
  list: Organization[]
  select: (org: Organization) => void
  remove: (org: Organization) => void
  connect: () => void
}) {
  if (!list.length) return <ConnectPrompt connect={connect} />
  return (
    <div className="stack">
      {list.map((org) => (
        <div key={org.organization_id} className="between line">
          <span>
            <b>{org.name}</b>
            <br />
            <code>{org.organization_id}</code>
          </span>
          <div className="actions">
            <button onClick={() => remove(org)}>Disconnect</button>
            <button className="primary" onClick={() => select(org)}>
              View runs <Icon name="arrow" />
            </button>
          </div>
        </div>
      ))}
      <button onClick={connect}>
        <Icon name="plus" />
        Connect organization
      </button>
    </div>
  )
}
