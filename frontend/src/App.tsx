import { useEffect, useRef, useState } from 'react'
import { Activity, ArrowDownRight, ArrowRight, Camera, CircleHelp, Layers3, LocateFixed, LogIn, LogOut, Map, Recycle, Route } from 'lucide-react'
import { api, human, message, type Session, type Site } from './api'
import { Capture } from './Capture'
import { Hotspots } from './Hotspots'
import { Recovery } from './Recovery'
import { ImpactView } from './Impact'

const tabs = [
  { id: 'overview', name: 'Overview', icon: Layers3 },
  { id: 'report', name: 'Report waste', icon: Camera },
  { id: 'map', name: 'Hotspots', icon: Map },
  { id: 'recovery', name: 'Recovery', icon: Route },
  { id: 'impact', name: 'Impact', icon: Activity },
] as const
type Tab = typeof tabs[number]['id']

export function App() {
  const [tab, setTab] = useState<Tab>('overview')
  const [session, setSession] = useState<Session>()
  const [token, setToken] = useState('')
  const [site, setSite] = useState('')
  const [status, setStatus] = useState('Checking API')
  const [authError, setAuthError] = useState('')
  const [signingIn, setSigningIn] = useState(false)
  const dialog = useRef<HTMLDialogElement>(null)
  const title = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    const abort = new AbortController()
    void api<{status: string}>('/healthz', '', { signal: abort.signal })
      .then(() => setStatus('API connected'), () => { if (!abort.signal.aborted) setStatus('API unavailable') })
    return () => abort.abort()
  }, [])

  function navigate(next: Tab) {
    setTab(next)
    title.current?.focus()
  }
  function openSite(id: string) {
    setSite(id)
    navigate('recovery')
  }
  function signIn() {
    setAuthError('')
    dialog.current?.showModal()
  }
  async function connect(form: HTMLFormElement) {
    const credential = String(new FormData(form).get('credential') ?? '').trim()
    setSigningIn(true)
    setAuthError('')
    try {
      const identity = await api<Session>('/api/session', credential)
      setSession(identity)
      setToken(credential)
      form.reset()
      dialog.current?.close()
    } catch (error) { setAuthError(message(error)) }
    finally { setSigningIn(false) }
  }
  function signOut() {
    setToken('')
    setSession(undefined)
    setSite('')
    navigate('overview')
  }

  const heading = tabs.find(item => item.id === tab)?.name
  return <div className="shell">
    <a className="skip" href="#main">Skip to content</a>
    <aside className="rail">
      <button className="brand" onClick={() => navigate('overview')}><span className="brand-mark"><Recycle size={23} /></span><span>ReclaimLoop<small>Waste recovery</small></span></button>
      <nav aria-label="Main navigation">{tabs.map(({ id, name, icon: Icon }) =>
        <button key={id} aria-current={tab === id ? 'page' : undefined} onClick={() => navigate(id)}><Icon size={19} /><span>{name}</span>{tab === id && <span className="nav-dot" />}</button>)}</nav>
      <div className="rail-footer"><CircleHelp size={18} /><span>Need access?<small>Ask your workspace operator.</small></span></div>
    </aside>
    <div className="workspace">
      <header className="topbar"><span className="crumb">{heading}</span><div className="flex items-center gap-3"><span className="connection"><i className={status === 'API connected' ? 'online' : ''} />{status}</span>
        {session ? <button className="button light small" onClick={signOut}><LogOut size={16} />Sign out <span className="role-chip">{human(session.actor.role)}</span></button> :
          <button className="button light small" onClick={signIn}><LogIn size={16} />Sign in</button>}</div></header>
      <main id="main" tabIndex={-1} className="content">
        <h1 ref={title} tabIndex={-1} className={tab === 'overview' ? 'sr-only' : 'page-title'}>{tab === 'overview' ? 'Recovery overview' : heading}</h1>
        {tab === 'overview' && <Overview token={token} openSite={openSite} navigate={navigate} />}
        {tab === 'report' && <Capture token={token} session={session} signIn={signIn} onSite={openSite} />}
        {tab === 'map' && <Hotspots token={token} signIn={signIn} onSite={openSite} />}
        {tab === 'recovery' && <Recovery key={token ? session?.actor.id : 'guest'} session={session} token={token} siteId={site} onSite={setSite} signIn={signIn} />}
        {tab === 'impact' && <ImpactView token={token} session={session} signIn={signIn} />}
      </main>
    </div>
    <dialog ref={dialog} aria-labelledby="sign-in-title" onClose={() => dialog.current?.querySelector('form')?.reset()}>
      <form onSubmit={event => { event.preventDefault(); void connect(event.currentTarget) }}>
        <h2 id="sign-in-title">Connect to your workspace</h2>
        <p className="muted">Use the access token issued by your workspace operator.</p>
        <label>Access token<input name="credential" type="password" required minLength={32} maxLength={512} autoComplete="off" /></label>
        {authError && <p role="alert" className="error">{authError}</p>}
        <div className="actions"><button className="button light" type="button" onClick={() => dialog.current?.close()}>Cancel</button><button className="button" disabled={signingIn}>{signingIn ? 'Connecting…' : 'Connect'}</button></div>
      </form>
    </dialog>
  </div>
}

function Overview({ token, openSite, navigate }: {
  token: string; openSite: (site: string) => void; navigate: (tab: Tab) => void
}) {
  const [queue, setQueue] = useState<Site[]>()
  const [issue, setIssue] = useState('')
  useEffect(() => {
    if (!token) return
    const abort = new AbortController()
    void api<Site[]>('/api/work-queue', token, { signal: abort.signal })
      .then(setQueue, error => { if (!abort.signal.aborted) setIssue(message(error)) })
    return () => abort.abort()
  }, [token])
  return <>
    <section className="hero" aria-labelledby="hero-title">
      <div className="hero-body"><span className="hero-icon"><Recycle size={20} /></span><h2 id="hero-title">A clear path from<br />report to recovery.</h2><p>Document waste, coordinate collection, and track what recyclers actually accept.</p>
        <button className="button lime" onClick={() => navigate('report')}><Camera size={18} /> Report waste <ArrowRight size={17} /></button></div>
      <div className="hero-pattern" aria-hidden="true"><i /><i /><i /><ArrowDownRight strokeWidth={1.3} /></div>
    </section>
    <div className="section-head"><div><h2>Workspace</h2><p>Find reports, manage recovery and review outcomes.</p></div></div>
    <div className="shortcut-grid">
      <button className="shortcut" onClick={() => navigate('map')}><span className="tile-icon"><LocateFixed size={21} /></span><strong>Explore hotspots</strong><span>Find nearby reports on the masked map.</span><ArrowRight size={18} className="tile-arrow" /></button>
      <button className="shortcut" onClick={() => navigate('recovery')}><span className="tile-icon amber"><Route size={21} /></span><strong>Recovery queue</strong><span>Track assignments, cleanup and receipts.</span><ArrowRight size={18} className="tile-arrow" /></button>
      <button className="shortcut" onClick={() => navigate('impact')}><span className="tile-icon lavender"><Activity size={21} /></span><strong>Measured impact</strong><span>Review recycler-accepted kilograms.</span><ArrowRight size={18} className="tile-arrow" /></button>
    </div>
    <section className="panel recent"><div className="section-head"><h2>Recent work</h2><button className="button light small" onClick={() => navigate('recovery')}>Open queue <ArrowRight size={16} /></button></div>
      {!token ? <p className="muted">Sign in to see reports and assignments for your role.</p> :
        issue ? <p role="alert" className="error">{issue}</p> : queue ? queue.length ?
          <ul className="record-list">{queue.slice(0, 4).map(row => <li key={row.site_id}><button onClick={() => openSite(row.site_id)}><span>Site {row.site_id.slice(0, 8)}</span><span className="badge">{human(row.status)}</span></button></li>)}</ul> :
          <p className="muted">Your queue is empty.</p> : <p role="status" className="muted">Loading your queue…</p>}
    </section>
  </>
}
