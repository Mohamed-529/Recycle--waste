import { useRef, useState } from 'react'
import { Camera, ScanLine, Send } from 'lucide-react'
import { api, digest, human, imageData, imageError, message, point, write, type Assessment, type Report, type Session } from './api'
import { Coordinates, emptyLocation, ImagePreview, Loading, Status } from './components'

export function Capture({ token, session, signIn, onSite }: {
  token: string; session?: Session; signIn: () => void; onSite: (site: string) => void
}) {
  const [file, setFile] = useState<File>()
  const [location, setLocation] = useState(emptyLocation)
  const [locality, setLocality] = useState('')
  const [condition, setCondition] = useState('unknown')
  const [consent, setConsent] = useState(false)
  const [analysis, setAnalysis] = useState<Assessment>()
  const [report, setReport] = useState<Report>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')
  const submission = useRef<{ signature: string; key: string } | undefined>(undefined)
  function select(image?: File) {
    const invalid = image ? imageError(image) : ''
    setError(invalid)
    setFile(invalid ? undefined : image)
    setAnalysis(undefined)
    setReport(undefined)
    submission.current = undefined
  }
  async function analyze() {
    if (!file) { setError('Choose an image first.'); return }
    if (!/^[a-z0-9-]{1,64}$/.test(locality)) { setError('Enter a locality ID, for example a service area code.'); return }
    setError(''); setBusy('analyze'); setAnalysis(undefined)
    try {
      const query = new URLSearchParams({ locality, condition })
      setAnalysis(await api<Assessment>('/api/materials/assess?' + query, '', { method: 'POST', body: imageData(file) }))
    } catch (failure) { setError(message(failure)) }
    finally { setBusy('') }
  }
  async function submit() {
    if (!file || !consent) { setError('Choose an image and confirm consent.'); return }
    setError(''); setBusy('submit')
    try {
      const accuracy = Number(location.accuracy)
      if (!Number.isFinite(accuracy) || accuracy <= 0 || accuracy > 1000) throw new Error('Enter an accuracy between 1 and 1000 metres.')
      const metadata = { location: point(location.lon, location.lat), accuracy_m: accuracy, consent: true, evidence_sha256: await digest(file) }
      const signature = JSON.stringify(metadata)
      if (submission.current?.signature !== signature) submission.current = { signature, key: crypto.randomUUID() }
      setReport(await api<Report>('/api/sites/report', token, write('POST', submission.current.key, imageData(file, metadata))))
    } catch (failure) { setError(message(failure)) }
    finally { setBusy('') }
  }

  return <div className="split">
    <section className="panel"><div className="section-head"><div><h2>Waste evidence</h2><p>Use a clear image of the material or litter.</p></div><Camera className="section-icon" /></div>
      <ImagePreview file={file} boxes={analysis?.evidence.detections} />
      <label className="file-label">Waste image<input type="file" accept="image/jpeg,image/png,image/webp" onChange={e => select(e.target.files?.[0])} disabled={!!busy} /></label>
      <p className="muted">JPEG, PNG or WebP up to 8 MiB.</p>
      <div className="form-grid"><label>Locality ID<input value={locality} maxLength={64} onChange={e => { setLocality(e.target.value); setAnalysis(undefined) }} disabled={!!busy} /></label>
        <label>Condition<select value={condition} onChange={e => { setCondition(e.target.value); setAnalysis(undefined) }} disabled={!!busy}><option value="unknown">Unknown</option><option value="clean">Clean</option><option value="contaminated">Contaminated</option></select></label></div>
      <button className="button light" onClick={() => void analyze()} disabled={!!busy}><ScanLine size={17} />{busy === 'analyze' ? 'Analyzing…' : 'Analyze image'}</button>
      {busy === 'analyze' && <Loading label="Analyzing evidence…" />}
      {analysis && <section className="result assessment" aria-label="Image assessment" role="status"><h3>{human(analysis.material)} material</h3>
        <p>{analysis.recyclable === null ? 'Recyclability undetermined' : analysis.recyclable ? 'Accepted under the locality policy' : 'Not accepted under the locality policy'}</p><p>{analysis.advice}</p>
        {analysis.evidence.detections.length > 0 ? <ul>{analysis.evidence.detections.map((box, index) => <li key={index}>{human(box.label)} · {Math.round(box.confidence * 100)}% model confidence</li>)}</ul> : <p>No supported detection. Review the image manually.</p>}
        <small>Model {analysis.evidence.model_version}{analysis.policy_version && ' · Policy ' + analysis.policy_version}{analysis.policy_source && ' · ' + analysis.policy_source}</small></section>}
    </section>
    <section className="panel"><div className="section-head"><div><h2>Report details</h2><p>Public map results use approximate locations.</p></div></div>
      <Coordinates value={location} onChange={setLocation} accuracy />
      <label className="check"><input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)} /> I consent to sharing this waste report with the recovery workspace.</label>
      {error && <p className="error" role="alert">{error}</p>}
      {!session ? <button className="button" onClick={signIn}>Sign in to submit</button> : session.actor.role !== 'reporter' ? <p className="muted">A reporter credential is required to submit.</p> :
        <button className="button" disabled={!!busy} onClick={() => void submit()}><Send size={17} /> {busy === 'submit' ? 'Submitting…' : 'Submit report'}</button>}
      {report && <div className="result" role="status"><strong>Report saved</strong> <Status value={report.disposition} /><p>Site {report.site_id.slice(0, 8)}</p><button className="button light small" onClick={() => onSite(report.site_id)}>View recovery status</button></div>}
    </section>
  </div>
}
