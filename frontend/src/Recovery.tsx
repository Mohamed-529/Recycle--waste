import { useCallback, useEffect, useRef, useState } from 'react'
import { ArrowRight, RefreshCw, Route } from 'lucide-react'
import { api, ApiError, human, message, photoPreview, write, type Session, type Site, type Verification } from './api'
import { Loading, Status, useObjectUrl } from './components'
import { RecoveryActions } from './RecoveryActions'
import { sitePath } from './operations'

export function Recovery({ token, session, siteId, onSite, signIn }: {
  token: string; session?: Session; siteId: string; onSite: (site: string) => void; signIn: () => void
}) {
  const [queue, setQueue] = useState<Site[]>([])
  const [site, setSite] = useState<Site>()
  const [verification, setVerification] = useState<Verification>()
  const [issue, setIssue] = useState('')
  const [feedback, setFeedback] = useState('')
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const keys = useRef(new Map<string, string>())
  const role = session?.actor.role
  const canReview = role === 'dispatcher' || role === 'verifier'

  const refresh = useCallback(async (signal?: AbortSignal) => {
    if (!token) return
    setLoading(true)
    try {
      const rows = await api<Site[]>('/api/work-queue', token, { signal })
      setQueue(rows)
      if (!siteId) return
      if (role === 'reporter') {
        setSite(rows.find(row => row.site_id === siteId))
        return
      }
      const path = sitePath(siteId)
      setSite(await api<Site>(path + '/assignment', token, { signal }))
      if (canReview) setVerification(await api<Verification>(path + '/verification', token, { signal }))
    } catch (error) {
      if (!signal?.aborted) setIssue(message(error))
    } finally { if (!signal?.aborted) setLoading(false) }
  }, [token, siteId, role, canReview])

  useEffect(() => {
    const controller = new AbortController()
    void refresh(controller.signal)
    return () => controller.abort()
  }, [refresh])

  async function mutate(action: string, payload: Record<string, unknown>, body?: FormData) {
    if (!siteId || saving) return
    const signature = JSON.stringify([siteId, action, payload])
    let key = keys.current.get(signature)
    if (!key) { key = crypto.randomUUID(); keys.current.set(signature, key) }
    setSaving(true); setIssue(''); setFeedback('')
    try {
      await api<Site>(sitePath(siteId) + '/' + action, token, write(action === 'status' ? 'PATCH' : 'POST', key, body ?? payload))
      setFeedback('Update saved.')
      await refresh()
    } catch (error) {
      setIssue(error instanceof ApiError && error.status === 409 ? message(error) + ' The latest state has been refreshed.' : message(error))
      if (error instanceof ApiError && error.status === 409) await refresh()
    } finally { setSaving(false) }
  }

  if (!session) return <section className="panel"><h2>Recovery workspace</h2><p className="muted">Sign in to see sites for your role.</p><button className="button" onClick={signIn}>Sign in to view recovery</button></section>
  const selected = site?.site_id === siteId ? site : undefined
  return <div className="split recovery">
    <section className="panel"><div className="section-head"><div><h2>Work queue</h2><p>{human(session.actor.role)} · {session.actor.tenant}</p></div><button className="button light icon-button" aria-label="Refresh queue" disabled={loading || saving} onClick={() => { setIssue(''); void refresh() }}><RefreshCw size={18} /></button></div>
      {loading && !queue.length && <Loading label="Loading work queue…" />}
      {loading && queue.length > 0 && <p role="status" className="muted">Refreshing queue…</p>}
      <ul className="record-list">{queue.map(row => <li key={row.site_id}><button aria-pressed={siteId === row.site_id} disabled={saving}
        onClick={() => { setIssue(''); setFeedback(''); setVerification(undefined); onSite(row.site_id) }}><span>Site {row.site_id.slice(0, 8)}</span><Status value={row.status} /><ArrowRight size={16} /></button></li>)}</ul>
      {!loading && !queue.length && <p className="muted">No sites in your queue.</p>}
    </section>
    <section className="panel"><div className="section-head"><div><h2>{selected ? 'Site ' + selected.site_id.slice(0, 8) : 'Site details'}</h2>{selected && <Status value={selected.status} />}</div><Route className="section-icon" /></div>
      {issue && <p role="alert" className="error">{issue}</p>}
      {feedback && <p role="status" className="success">{feedback}</p>}
      {saving && !feedback && <p role="status" className="muted">Saving update…</p>}
      {!selected ? <p className="muted">Select a site from the queue.</p> : <>
        {(selected.collector_id || selected.facility_id || selected.location) && <dl className="details">
          {selected.collector_id && <><dt>Collector</dt><dd>{selected.collector_id}</dd></>}{selected.facility_id && <><dt>Facility</dt><dd>{selected.facility_id}</dd></>}
          {selected.location && <><dt>Authorized location</dt><dd>{selected.location.coordinates.map(value => value.toFixed(5)).join(', ')}</dd></>}
        </dl>}
        {canReview && verification && <ReviewEvidence key={selected.site_id} verification={verification} id={selected.site_id} token={token} />}
        <RecoveryActions key={selected.site_id + ':' + selected.revision} session={session} site={selected} verification={verification} mutate={mutate} busy={loading || saving} />
      </>}
    </section>
  </div>
}

function ReviewEvidence({ verification, id, token }: { verification: Verification; id: string; token: string }) {
  const [pictures, setPictures] = useState<Blob[]>()
  const [loading, setLoading] = useState(false)
  const [issue, setIssue] = useState('')
  const before = useObjectUrl(pictures?.[0]), after = useObjectUrl(pictures?.[1])
  async function load() {
    setIssue(''); setLoading(true)
    try { setPictures(await Promise.all(['before', 'after'].map(side => photoPreview(sitePath(id) + '/verification/' + side, token)))) }
    catch (error) { setIssue(message(error)) }
    finally { setLoading(false) }
  }
  return <div className="review-evidence">
    {verification.cleanup && <><h3>Cleanup evidence</h3><Status value={verification.cleanup.evidence_state} />
      <p className="muted">Model hint: {human(verification.cleanup.model_hint)}. Human review is required.</p>
      <button className="button light small" disabled={loading} onClick={() => void load()}>Load before and after photos</button>
      {loading && <Loading label="Loading cleanup evidence…" variant="media" />}
      {issue && <p role="alert" className="error">{issue}</p>}
      {before && after && <div className="form-grid comparison"><figure><figcaption>Before cleanup</figcaption><img src={before} alt="Before cleanup, privacy-blurred" /></figure><figure><figcaption>After cleanup</figcaption><img src={after} alt="After cleanup, privacy-blurred" /></figure></div>}</>}
    {verification.receipt && <><h3>Facility receipt</h3><Status value={verification.receipt.receipt_state} />
      <p>{verification.receipt.external_id} · {human(verification.receipt.material)} · {verification.receipt.net_g / 1000} kg net</p>
      <details><summary>Receipt details</summary><p>Gross {verification.receipt.gross_g / 1000} kg · Tare {verification.receipt.tare_g / 1000} kg</p><p className="breakable">SHA-256 {verification.receipt.evidence_sha256}</p></details></>}
  </div>
}
