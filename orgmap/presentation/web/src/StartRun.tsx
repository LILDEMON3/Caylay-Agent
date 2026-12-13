import { useState } from 'react'
import { orgPath, request } from './api'
import { Dialog, Icon, Submit } from './common'
import type { Organization } from './types'
import { sourceKinds, sourceAdapters } from './constants'

export function StartRun({
  org,
  environment,
  select,
}: {
  org: Organization
  environment: string
  select: (id: string) => void
}) {
  const [open, show] = useState(false)
  return (
    <>
      <button className="primary" onClick={() => show(true)}>
        <Icon name="plus" />
        New run
      </button>
      {open && (
        <Dialog title="Start a run" close={() => show(false)}>
          <p>
            <b>{environment}</b> · {org.name} ({org.organization_id})
          </p>
          <RunForm org={org} environment={environment} select={select} />
        </Dialog>
      )}
    </>
  )
}
function RunForm({
  org,
  environment,
  select,
}: {
  org: Organization
  environment: string
  select: (id: string) => void
}) {
  const [seeds, set] = useState('')
  const [bindings, bind] = useState(
    sourceKinds.map((kind) => ({
      kind,
      source_id: kind,
      adapter: sourceAdapters[0],
      resource: '',
    })),
  )
  function update(index: number, change: { adapter?: string; resource?: string }) {
    bind((rows) => rows.map((item, i) => (index === i ? { ...item, ...change } : item)))
  }
  const accounts = seeds
    .split('\n')
    .map((s) => s.trim())
    .filter(Boolean)
  return (
    <Submit
      action={async () => {
        const result = await request<{ run_id: string }>(orgPath(org) + '/runs', {
          seeds: accounts,
          sources: bindings,
        })
        select(result.run_id)
      }}
    >
      <label>
        Seed account IDs, one per line
        <textarea required value={seeds} onChange={(e) => set(e.target.value)} />
      </label>
      <small>
        Use the worker’s configured resource name or a mounted filename. Keep addresses and
        credentials on the worker.
      </small>
      {bindings.map((binding, i) => (
        <div key={binding.kind} className="binding">
          <label>
            Adapter
            <select
              value={binding.adapter}
              onChange={(e) => update(i, { adapter: e.target.value })}
            >
              {sourceAdapters.map((adapter) => (
                <option key={adapter}>{adapter}</option>
              ))}
            </select>
          </label>
          <label>
            {binding.kind} resource
            <input
              required
              value={binding.resource}
              onChange={(e) => update(i, { resource: e.target.value })}
            />
          </label>
        </div>
      ))}
      <small>Starting this pipeline may incur provider costs.</small>
      <button disabled={!accounts.length} className="primary">
        Start run in {environment.toLowerCase()}
      </button>
    </Submit>
  )
}
