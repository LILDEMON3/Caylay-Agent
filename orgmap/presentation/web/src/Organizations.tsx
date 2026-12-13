import { useState } from 'react'
import { Icon, Load } from './common'
import type { Organization, Resource } from './types'

export function Organizations({
  directory,
  select,
  refresh,
  current,
}: {
  directory: Resource<Organization[]>
  select: (org: Organization) => void
  refresh: () => void
  current?: Organization
}) {
  const [query, search] = useState('')
  const term = query.trim().toLowerCase()
  return (
    <div className="stack">
      <div className="between">
        <input
          type="search"
          value={query}
          aria-label="Find organization"
          placeholder="Search by name or ID"
          onChange={(e) => search(e.target.value)}
        />
        <button onClick={refresh} aria-label="Refresh organizations">
          <Icon name="refresh" />
        </button>
      </div>
      <Load state={directory}>
        {(items) => {
          const filtered = items.filter((item) =>
            [item.name, item.organization_id].some((v) => v.toLowerCase().includes(term)),
          )
          if (!items.length)
            return (
              <p>
                No active organizations in the registry. Ask your operator to register or activate
                one.
              </p>
            )
          if (!filtered.length) return <p>No organizations match this search.</p>
          return filtered.map((org) => (
            <button
              key={org.organization_id}
              className="between org-option"
              onClick={() => select(org)}
            >
              <span>
                <b>{org.name}</b>
                <br />
                <code>{org.organization_id}</code>
              </span>
              <Icon name={current?.organization_id === org.organization_id ? 'check' : 'arrow'} />
            </button>
          ))
        }}
      </Load>
    </div>
  )
}
