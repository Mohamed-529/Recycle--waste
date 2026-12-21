import { useState } from 'react'
import { Activity, Recycle, Scale } from 'lucide-react'
import { api, human, message, type Impact, type Session } from './api'
import { Loading } from './components'

const format = new Intl.NumberFormat(undefined, { maximumFractionDigits: 3 })
const day = (before: number) => new Date(Date.now() - before * 86_400_000).toISOString().slice(0, 10)

export function ImpactView({ token, session, signIn }: { token: string; session?: Session; signIn: () => void }) {
  const [dataset, setDataset] = useState('operational')
  const [result, setResult] = useState<{ dataset: string; data: Impact }>()
  const [busy, setBusy] = useState(false)
  const [issue, setIssue] = useState('')
  const allowed = session && ['dispatcher', 'verifier'].includes(session.actor.role)
  async function load(form: HTMLFormElement) {
    const values = new FormData(form)
    setBusy(true); setIssue('')
    try {
      const start = String(values.get('start'))
      const end = String(values.get('end'))
      const endDay = new Date(end + 'T00:00:00Z')
      endDay.setUTCDate(endDay.getUTCDate() + 1)
      const query = new URLSearchParams({ dataset, start: start + 'T00:00:00Z', end: endDay.toISOString() })
      setResult({ dataset, data: await api<Impact>('/api/impact/summary?' + query, token) })
    } catch (failure) { setIssue(message(failure)) }
    finally { setBusy(false) }
  }
  return <section className="panel impact-panel">
    <div className="section-head"><div><h2>Receipt-backed results</h2><p>Accepted net mass from verified recycler receipts. Dates use UTC.</p></div><Activity className="section-icon" /></div>
    {!session ? <button className="button" onClick={signIn}>Sign in to view impact</button> : !allowed ? <p className="muted">Impact totals are available to dispatchers and verifiers.</p> :
      <form className="impact-form" onSubmit={e => { e.preventDefault(); void load(e.currentTarget) }}>
        <label>Dataset<select value={dataset} onChange={e => { setDataset(e.target.value); setResult(undefined) }} disabled={busy}><option value="operational">Operational</option><option value="demo">Demo records</option></select></label>
        <label>Start date<input name="start" type="date" defaultValue={day(30)} required /></label><label>End date<input name="end" type="date" defaultValue={day(0)} required /></label>
        <button className="button" disabled={busy}>{busy ? 'Loading…' : 'Load summary'}</button>
      </form>}
    {issue && <p className="error" role="alert">{issue}</p>}
    {busy && <Loading label="Loading verified receipt totals…" variant="metrics" />}
    {!busy && result && <div className="impact-results" role="status">
      <p className="dataset-label">{result.dataset === 'demo' ? 'Demo dataset · Test receipts' : 'Operational dataset'}</p>
      <div className="shortcut-grid">
        <div className="metric metric-primary"><Scale size={20} /><strong>{format.format(Number(result.data.measured_diverted_kg))} <small>kg</small></strong><span>Measured accepted mass</span></div>
        <div className="metric"><Recycle size={20} /><strong>{result.data.verified_receipts}</strong><span>Verified receipts</span></div>
        <div className="metric"><Activity size={20} /><strong>{result.data.modeled_kg_co2e === null ? 'Unavailable' : format.format(Number(result.data.modeled_kg_co2e)) + ' kg'}</strong><span>Modeled CO₂e</span></div>
      </div>
      {result.data.materials.length ? <table><caption>Material breakdown</caption><thead><tr><th scope="col">Material</th><th scope="col">Measured kg</th><th scope="col">Receipts</th><th scope="col">Modeled CO₂e</th></tr></thead><tbody>
        {result.data.materials.map(row => <tr key={row.material}><th scope="row">{human(row.material)}</th><td>{format.format(Number(row.measured_diverted_kg))}</td><td>{row.verified_receipts}</td><td>{row.estimate ? <>{row.estimate.kg_co2e} kg <small>({row.estimate.low_kg_co2e}–{row.estimate.high_kg_co2e}) · {row.estimate.factor.region} · {row.estimate.factor.version}</small></> : 'Unavailable'}</td></tr>)}
      </tbody></table> : <p className="muted">No verified receipts in this date range.</p>}
    </div>}
  </section>
}
