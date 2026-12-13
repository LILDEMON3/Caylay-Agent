import { useState } from 'react'
import { orgPath, useData } from './api'
import { Icon, Load, Status, date } from './common'
import { StartRun } from './StartRun'
import { Illustration } from './Illustration'
import { statuses } from './constants'
import type { Organization, RunPage } from './types'
export function SelectPrompt({ choose }: { choose: () => void }) {
  return (
    <div className="empty">
      <Illustration />
      <h2>Select an organization</h2>
      <p>Choose an active organization to view or start runs.</p>
      <button className="primary" onClick={choose}>
        <Icon name="org" />
        Select organization
      </button>
    </div>
  )
}
function duration(start: string, finish: string | null) {
  if (!finish) return '—'
  const s = Math.round((Date.parse(finish) - Date.parse(start)) / 1000)
  return s < 60 ? s + 's' : Math.floor(s / 60) + 'm ' + (s % 60) + 's'
}
export function History({
  org,
  select,
  choose,
  environment,
  refresh,
  revision,
}: {
  org?: Organization
  select: (id: string) => void
  choose: () => void
  environment: string
  refresh: () => void
  revision: number
}) {
  const [prefix, search] = useState(''),
    [status, filter] = useState(''),
    [pages, page] = useState<string[]>([])
  const params = new URLSearchParams({ prefix })
  if (status) params.set('status', status)
  if (pages.length) params.set('cursor', pages.at(-1)!)
  const rows = useData<RunPage>(org && orgPath(org) + '/runs?' + params, org, revision)
  return (
    <>
      {org && (
        <div className="between run-actions">
          <span>
            {org.name} · {org.organization_id}
          </span>
          <StartRun org={org} environment={environment} select={select} />
        </div>
      )}
      <div className="toolbar">
        <label className="search">
          <Icon name="search" />
          <input
            type="search"
            placeholder="Search by run ID"
            aria-label="Search by run ID"
            disabled={!org}
            value={prefix}
            onChange={(e) => {
              page([])
              search(e.target.value.replace(/[^a-f\d-]/gi, '').slice(0, 36))
            }}
          />
        </label>
        <label className="filter">
          <Icon name="filter" />
          <select
            aria-label="Run status"
            disabled={!org}
            value={status}
            onChange={(e) => {
              page([])
              filter(e.target.value)
            }}
          >
            <option value="">All statuses</option>
            {statuses.map((s) => (
              <option key={s} value={s}>
                {s[0].toUpperCase() + s.slice(1)}
              </option>
            ))}
          </select>
          <Icon name="down" size={15} />
        </label>
        <button
          className="refresh"
          onClick={refresh}
          title="Refresh runs and connection"
          aria-label="Refresh"
        >
          <Icon name="refresh" />
          <span>Refresh</span>
        </button>
      </div>
      <div className="runrow heading label">
        <span>Run ID</span>
        <span>Status</span>
        <span>Seeds</span>
        <span>Created</span>
        <span>Duration</span>
      </div>
      {org ? (
        <Load state={rows}>
          {(data) => (
            <>
              {data.items.map((row) => (
                <button key={row.run_id} className="runrow item" onClick={() => select(row.run_id)}>
                  <code title={row.run_id}>{row.run_id}</code>
                  <Status value={row.status} />
                  <span>{row.seed_count}</span>
                  <span>{date(row.created_at)}</span>
                  <span>{duration(row.created_at, row.finished_at)}</span>
                  <Icon name="right" />
                </button>
              ))}
              {!data.items.length && (
                <div className="empty">
                  <Illustration />
                  <h2>{prefix || status ? 'No matching runs' : 'No runs yet'}</h2>
                  <p>
                    {prefix || status
                      ? 'Try another run ID or status.'
                      : 'Runs will appear here once they’re created.'}
                  </p>
                </div>
              )}
              <div className="pager">
                {pages.length > 0 && (
                  <button onClick={() => page(pages.slice(0, -1))}>Previous</button>
                )}
                {data.next_cursor && (
                  <button onClick={() => page([...pages, data.next_cursor!])}>Next page</button>
                )}
              </div>
            </>
          )}
        </Load>
      ) : (
        <SelectPrompt choose={choose} />
      )}
    </>
  )
}
