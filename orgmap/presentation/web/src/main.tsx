import { Versions } from './Versions'
import { Evidence } from './Evidence'
import { Review } from './Review'
import { Ratings } from './Ratings'
import { Monitor, Board } from './Monitor'
import { Traces } from './Traces'
import { useState } from 'react'
import { createRoot } from 'react-dom/client'
import { orgPath, useData } from './api'
import { Dialog, Icon, Load } from './common'
import { navigation, refreshMs, reviewPages, workspacePages } from './constants'
import { History, SelectPrompt } from './History'
import { Organizations } from './Organizations'
import type { Config, Organization, Page, Session } from './types'
import './tokens.css'
import './style.css'

function Console({ config }: { config: Config }) {
  const [{ org, page, run }, navigate] = useState<Session>({ page: 'runs' })
  const [modal, show] = useState<'switch' | 'help' | null>(null)
  const [collapsed, collapse] = useState(false),
    [mobile, menu] = useState(false)
  const [revision, setRevision] = useState(0)
  const health = useData<{ status: string }>('health', undefined, revision, refreshMs)
  const online = health.data?.status === 'ok'
  const refresh = () => setRevision((v) => v + 1)
  const directory = useData<Organization[]>('organizations', undefined, revision)
  const choose = () => show('switch'),
    close = () => show(null)
  function visit(next: Page) {
    navigate({ org, run, page: next })
    menu(false)
    window.scrollTo(0, 0)
  }
  function select(item: Organization) {
    navigate({ org: item, page: 'runs' })
    close()
    menu(false)
  }
  const chooser = <Organizations {...{ directory, select, refresh }} current={org} />
  const review = reviewPages.some((p) => p === page)
  const environment = config.env === 'test' ? 'Test' : 'Production'
  const tabs = (pages: readonly Page[]) =>
    pages.map((p) => (
      <button
        key={p}
        aria-current={page === p ? 'page' : undefined}
        title={navigation[p][0]}
        onClick={() => visit(p)}
      >
        <Icon name={p} />
        <span>{navigation[p][0]}</span>
      </button>
    ))
  function content() {
    if (page === 'org') return chooser
    if (page === 'runs')
      return (
        <History
          key={org?.organization_id}
          {...{ org, choose, refresh, revision, environment }}
          select={(id) => navigate({ org, page: 'monitor', run: id })}
        />
      )
    if (!org) return <SelectPrompt choose={choose} />
    if (page === 'versions') return <Versions org={org} config={config} />
    if (review && !run)
      return (
        <div className="empty">
          <h2>Choose a run</h2>
          <p>Open a run to view {navigation[page][0].toLowerCase()}.</p>
          <button className="primary" onClick={() => visit('runs')}>
            Browse runs
          </button>
        </div>
      )
    if (run) {
      const scope = { org, run, path: orgPath(org) + '/runs/' + run, visit }
      if (page === 'monitor') return <Monitor scope={scope} />
      if (page === 'evidence') return <Evidence key={run} scope={scope} />
      if (page === 'board') return <Board scope={scope} />
      if (page === 'traces') return <Traces scope={scope} />
      if (page === 'ratings') return <Ratings scope={scope} />
      if (review) return <Review page={page} scope={scope} />
    }
    return null
  }
  return (
    <div className={'shell' + (collapsed ? ' collapsed' : '') + (mobile ? ' open' : '')}>
      {mobile && (
        <button className="scrim" aria-label="Close navigation" onClick={() => menu(false)} />
      )}
      <aside>
        <div className="brand">
          <button onClick={() => visit('runs')} aria-label="Cornucopia Console home">
            <img src="/mark.svg" alt="" />
            <span>
              Cornucopia
              <br />
              Console
            </span>
          </button>
          <button
            className="fold"
            title="Toggle sidebar"
            aria-label="Toggle sidebar"
            onClick={() => {
              if (!mobile) collapse(!collapsed)
              menu(false)
            }}
          >
            <Icon name="collapse" size={17} />
          </button>
        </div>
        <button className="switch" title="Select organization" onClick={choose}>
          <Icon name="org" />
          <span>{org?.name || 'Select organization'}</span>
          <Icon name="swap" size={16} />
        </button>
        <nav>
          <h3>Workspace</h3>
          {tabs(workspacePages)}
          <h3>Run review</h3>
          {tabs(reviewPages)}
        </nav>
        <button className="connection" title="Backend connection" onClick={() => show('help')}>
          <Icon name="database" />
          <span>
            Backend <i className={online ? 'live' : ''} />
            <small>{health.pending ? 'Checking…' : online ? 'Connected' : 'Unavailable'}</small>
          </span>
        </button>
      </aside>
      <main>
        <header className="top between">
          <div className="crumb label">
            <button className="mobile icon" aria-label="Menu" onClick={() => menu(true)}>
              <Icon name="menu" />
            </button>
            <button className="wordmark" onClick={() => visit('runs')}>
              <img src="/mark.svg" width="30" alt="" />
              Cornucopia
            </button>
            <b>//</b>
            <div className="trail">
              <button onClick={() => visit('runs')}>{review ? 'Runs' : 'Workspace'}</button>
              <Icon name="right" size={13} />
              {run && review && (
                <>
                  {run.slice(0, 8)}
                  <Icon name="right" size={13} />
                </>
              )}
              {navigation[page][0]}
            </div>
          </div>
          <div className="actions">
            <button className={'env label ' + config.env} onClick={() => show('help')}>
              <Icon name={config.env === 'test' ? 'test' : 'database'} size={15} />
              {environment}
              <span> environment</span>
            </button>
            <button className="icon" onClick={() => show('help')} aria-label="Console help">
              <Icon name="help" size={20} />
            </button>
          </div>
        </header>
        {org && (
          <button className="mobile-org" onClick={() => show('switch')}>
            <Icon name="org" />
            {org.name}
            <Icon name="swap" />
          </button>
        )}
        <div className="title">
          <h1>{navigation[page][0]}</h1>
          <p>{navigation[page][1]}</p>
        </div>
        <div key={JSON.stringify([org && orgPath(org), run, page])}>{content()}</div>
      </main>
      {modal === 'switch' && (
        <Dialog title="Select organization" close={close}>
          {chooser}
        </Dialog>
      )}
      {modal === 'help' && (
        <Dialog title="Console connection" close={close}>
          <div className="line">
            {environment} environment · {config.backend}
          </div>
          <p>
            {online ? 'The API and registry are available.' : health.error || 'Checking backend…'}
          </p>
          <p>
            Select an organization and open a run to view the monitor. Use Run review to inspect its
            results. Switch organizations in the sidebar.
          </p>
          <p>The environment and backend are fixed when this console starts.</p>
          <button onClick={refresh}>
            <Icon name="refresh" />
            Check connection
          </button>
        </Dialog>
      )}
    </div>
  )
}
function App() {
  return (
    <Load state={useData<Config>('/config.json')}>{(config) => <Console config={config} />}</Load>
  )
}
createRoot(document.getElementById('root')!).render(<App />)
