import { useEffect, useRef, useState } from 'react'
import { OrgChart } from 'd3-org-chart'
import { chartSize } from './constants'
import { Icon, Status } from './common'
import type { ChartDatum, Person, ReviewScope, Tree } from './types'

export const nameOf = (person: Person) => person.fields.identity || person.id
function chartRows(tree: Tree): ChartDatum[] {
  // The chart requires exactly one root. Use internal keys so person IDs can never
  // collide with grouping labels or become element IDs in D3.
  const ids = new Map([...tree.nodes, ...tree.above].map((p, i) => [p.id, 'n' + i]))
  const above = new Set(tree.above.map((p) => p.id))
  const groups: ChartDatum[] = [{ id: 'root', label: 'Organization' }]
  const members = tree.nodes.map((person) => ({
    id: ids.get(person.id)!,
    person,
    parentId: person.parentId ? (ids.get(person.parentId) ?? 'unplaced') : 'unplaced',
  }))
  if (members.some((p) => p.parentId === 'unplaced'))
    groups.push({ id: 'unplaced', parentId: 'root', label: 'Unplaced' })
  const band = tree.above.map((person) => ({
    id: ids.get(person.id)!,
    person,
    parentId: person.parentId && above.has(person.parentId) ? ids.get(person.parentId) : 'root',
  }))
  return [...groups, ...band, ...members]
}
function markup({ data }: { data: ChartDatum }) {
  // D3 accepts HTML strings. Only serialize text nodes created by the browser.
  const el = document.createElement('div')
  const p = data.person
  el.className = 'chart-card'
  if (!p) {
    el.textContent = data.label ?? ''
    el.classList.add('group')
    return el.outerHTML
  }
  el.classList.add(p.confidence ?? 'unknown')
  if (p.shadow) el.classList.add('shadow')
  const title = document.createElement('b'),
    role = document.createElement('span'),
    tags = document.createElement('small')
  title.textContent = nameOf(p)
  role.textContent = p.fields.function || p.fields.unit || p.id
  tags.textContent = [
    p.confidence,
    p.partial ? 'Partial' : '',
    p.shadow ? 'Shadow' : '',
    p.fields.relation_to_unit === 'higher_echelon' ? 'Above' : '',
  ]
    .filter(Boolean)
    .join(' · ')
  el.append(title, role, tags)
  return el.outerHTML
}
function Chart({ scope }: { scope: ReviewScope }) {
  const ref = useRef<HTMLDivElement>(null),
    chart = useRef<OrgChart | null>(null)
  const { tree, inspect } = scope
  useEffect(() => {
    const element = ref.current!
    const c = new OrgChart()
      .container(element)
      .data(chartRows(tree))
      .svgHeight(element.clientHeight)
      .nodeHeight(() => chartSize.height)
      .nodeWidth(() => chartSize.width)
      .duration(chartSize.duration)
      .initialExpandLevel(chartSize.levels)
      .nodeContent(markup)
      .onNodeClick(({ data }) => {
        if (data.person) inspect(data.person.id)
      })
      .render()
    chart.current = c
    const observer = new ResizeObserver(() => c.svgHeight(element.clientHeight).render())
    observer.observe(element)
    return () => {
      observer.disconnect()
      c.clear()
      element.replaceChildren()
    }
  }, [tree, inspect])
  return (
    <div className="chart">
      <div className="canvas" ref={ref} />
      <div className="actions">
        <button title="Zoom in" onClick={() => chart.current?.zoomIn()}>
          <Icon name="plus" />
        </button>
        <button title="Zoom out" onClick={() => chart.current?.zoomOut()}>
          <Icon name="minus" />
        </button>
        <button title="Fit chart" onClick={() => chart.current?.fit()}>
          <Icon name="fit" />
        </button>
      </div>
    </div>
  )
}
function Group({ title, people, scope }: { title: string; people: Person[]; scope: ReviewScope }) {
  const [count, show] = useState<number>(chartSize.page)
  if (!people.length) return null
  return (
    <section className="stack">
      <h3>
        {title} · {people.length}
      </h3>
      <div className="cards">
        {people.slice(0, count).map((p) => (
          <button
            key={p.id}
            className={'person ' + (p.shadow ? 'shadow' : '')}
            onClick={() => scope.inspect(p.id)}
          >
            <strong>{nameOf(p)}</strong>
            <small>{p.fields.function || p.id}</small>
            <div className="actions">
              {p.confidence && <Status value={p.confidence} />}
              {p.partial && <small>Partial</small>}
              {p.shadow && <small>Shadow</small>}
            </div>
          </button>
        ))}
      </div>
      {people.length > count && (
        <button onClick={() => show(count + chartSize.page)}>Show more</button>
      )}
    </section>
  )
}
export function OrganizationTree({ scope }: { scope: ReviewScope }) {
  const { tree, people } = scope
  const [search, filter] = useState(''),
    [list, toggle] = useState(false)
  const term = search.trim().toLowerCase()
  const matches = term
    ? [...people.values()].filter((p) =>
        [p.id, ...Object.values(p.fields)].some((s) => s.toLowerCase().includes(term)),
      )
    : []
  return (
    <div className="stack">
      <div className="between">
        <label className="search">
          <Icon name="search" />
          <input
            type="search"
            aria-label="Find a person"
            value={search}
            placeholder="Find a person"
            onChange={(e) => filter(e.target.value)}
          />
        </label>
        <div className="actions">
          <button aria-pressed={!list} onClick={() => toggle(false)}>
            Chart
          </button>
          <button aria-pressed={list} onClick={() => toggle(true)}>
            List
          </button>
        </div>
      </div>
      <div className="actions">
        <small>Membership confidence</small>
        {['high', 'medium', 'low'].map((value) => (
          <Status key={value} value={value} />
        ))}
      </div>
      {term ? (
        matches.length ? (
          <Group title="Matches" people={matches} scope={scope} />
        ) : (
          <p>No matching people.</p>
        )
      ) : (
        <>
          <Group title="Above the unit" people={tree.above} scope={scope} />
          {!list && tree.nodes.length > 0 && <Chart scope={scope} />}
          {list && (
            <Group title="Members" people={tree.nodes.filter((p) => p.parentId)} scope={scope} />
          )}
          <Group title="Unplaced" people={tree.nodes.filter((p) => !p.parentId)} scope={scope} />
          {Object.entries(tree.other_units).map(([unit, items]) => (
            <Group key={unit} title={'Other units / ' + unit} people={items} scope={scope} />
          ))}
          <Group title="Service and liaison" people={tree.service} scope={scope} />
          <Group title="External and unresolved" people={tree.external} scope={scope} />
          {!people.size && <p>No people in this revision.</p>}
        </>
      )}
    </div>
  )
}
