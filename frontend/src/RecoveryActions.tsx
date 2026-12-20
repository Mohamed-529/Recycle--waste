import { useState, type FormEvent } from 'react'
import { Camera, ClipboardCheck, FileCheck2 } from 'lucide-react'
import { digest, human, imageData, imageError, message, point, type Session, type Site, type Verification } from './api'
import { Coordinates, emptyLocation, ImagePreview } from './components'
import { localInputNow, nextStates, timestamp } from './operations'

export type Mutation = (action: string, payload: Record<string, unknown>, body?: FormData) => Promise<void>
const values = (event: FormEvent<HTMLFormElement>) => {
  event.preventDefault()
  return new FormData(event.currentTarget)
}
const text = (form: FormData, key: string) => String(form.get(key) ?? '')

export function RecoveryActions({ session, site, verification, mutate, busy }: {
  session: Session; site: Site; verification?: Verification; mutate: Mutation; busy: boolean
}) {
  const { role, id } = session.actor
  const options = nextStates(site, role, id)
  const [action, setAction] = useState(options[0] ?? '')
  return <>
    {options.length > 0 && <form className="action-form" onSubmit={event => {
      const form = values(event)
      void mutate('status', { status: action, revision: site.revision, reason: text(form, 'reason'),
        ...(action === 'ASSIGNED' ? { collector_id: form.get('collector'), facility_id: form.get('facility') } : {}),
      })
    }}>
      <h3>Update recovery status</h3><label>Next status<select value={action} onChange={event => setAction(event.target.value)}>{options.map(item => <option key={item} value={item}>{human(item)}</option>)}</select></label>
      {action === 'ASSIGNED' && <div className="form-grid">{(['collector', 'recycler'] as const).map(actorRole =>
        <label key={actorRole}>{actorRole === 'collector' ? 'Collector' : 'Recycler facility'}<select name={actorRole === 'collector' ? 'collector' : 'facility'} required defaultValue=""><option value="">Select</option>{session.assignees.filter(actor => actor.role === actorRole).map(actor => <option key={actor.id}>{actor.id}</option>)}</select></label>)}</div>}
      <label>Reason<input name="reason" minLength={3} maxLength={500} required /></label><button className="button" disabled={busy}>Save status</button>
    </form>}
    {role === 'collector' && id === site.collector_id && ['COLLECTED', 'DELIVERED'].includes(site.status) && <CleanupForm site={site} mutate={mutate} busy={busy} />}
    {role === 'recycler' && id === site.facility_id && site.status === 'DELIVERED' && <ReceiptForm site={site} mutate={mutate} busy={busy} />}
    {role === 'verifier' && verification?.cleanup?.evidence_state === 'pending_review' && <ReviewForm target="cleanup/review" site={site} mutate={mutate} busy={busy} />}
    {role === 'verifier' && verification?.receipt?.receipt_state === 'pending_review' && <ReviewForm target="receipts/review" site={site} mutate={mutate} busy={busy} />}
    {role === 'verifier' && site.status === 'RECEIPT_VERIFIED' && <ReviewForm target="complete" site={site} mutate={mutate} busy={busy} />}
  </>
}

function CleanupForm({ site, mutate, busy }: { site: Site; mutate: Mutation; busy: boolean }) {
  const [after, setAfter] = useState<File>()
  const [location, setLocation] = useState(site.location ? {
    lon: String(site.location.coordinates[0]), lat: String(site.location.coordinates[1]), accuracy: '',
  } : emptyLocation)
  const [issue, setIssue] = useState('')
  const [working, setWorking] = useState(false)
  async function upload(form: FormData) {
    setIssue('')
    if (!after) { setIssue('Choose an after photo.'); return }
    setWorking(true)
    try {
      const accuracy = Number(location.accuracy)
      if (!Number.isFinite(accuracy) || accuracy < 1 || accuracy > 25) throw new Error('Enter a location accuracy between 1 and 25 metres.')
      const metadata = { revision: site.revision, location: point(location.lon, location.lat), accuracy_m: accuracy,
        consent: true, evidence_sha256: await digest(after), captured_at: timestamp(text(form, 'captured')) }
      await mutate('verify-cleanup', metadata, imageData(after, metadata))
    } catch (failure) { setIssue(message(failure)) }
    finally { setWorking(false) }
  }
  return <form className="action-form" onSubmit={event => void upload(values(event))}>
    <h3><Camera size={19} /> Cleanup evidence</h3>
    <label>After photo<input type="file" accept="image/jpeg,image/png,image/webp" required onChange={event => {
      const file = event.target.files?.[0]
      const error = file ? imageError(file) : ''
      setIssue(error); setAfter(error ? undefined : file)
    }} /></label>
    {after && <ImagePreview file={after} />}
    <Coordinates value={location} onChange={setLocation} accuracy />
    <label>Capture time<input name="captured" type="datetime-local" step="1" defaultValue={localInputNow()} required /></label>
    <label className="check"><input type="checkbox" required /> I consent to submit this evidence for independent review.</label>
    {issue && <p role="alert" className="error">{issue}</p>}
    <button className="button" disabled={busy || working}>Send cleanup evidence</button>
  </form>
}

function ReceiptForm({ site, mutate, busy }: { site: Site; mutate: Mutation; busy: boolean }) {
  const [issue, setIssue] = useState('')
  const [working, setWorking] = useState(false)
  async function submit(form: FormData) {
    setIssue(''); setWorking(true)
    try {
      const evidence = form.get('source')
      if (!(evidence instanceof File) || !evidence.size || evidence.size > 8 * 1024 * 1024) throw new Error('Choose a source receipt up to 8 MiB.')
      await mutate('receipts', {
        revision: site.revision, external_id: text(form, 'external'), evidence_sha256: await digest(evidence),
        measured_at: timestamp(text(form, 'measured')), material: text(form, 'material'),
        gross_kg: text(form, 'gross'), tare_kg: text(form, 'tare'), net_kg: text(form, 'net'),
        acknowledgement: true, dataset: text(form, 'dataset'),
      })
    } catch (failure) { setIssue(message(failure)) }
    finally { setWorking(false) }
  }
  return <form className="action-form" onSubmit={event => void submit(values(event))}>
    <h3><FileCheck2 size={19} /> Recycler receipt</h3>
    <label>Facility receipt ID<input name="external" pattern="[a-zA-Z0-9_\-]{1,64}" required /></label>
    <label>Source receipt file (SHA-256 only)<input name="source" type="file" required /></label>
    <div className="form-grid">{['gross', 'tare', 'net'].map(key => <label key={key}>{key[0].toUpperCase() + key.slice(1)} kg<input name={key} type="number" min="0" max="999999.999" step="0.001" required /></label>)}</div>
    <label>Accepted material<select name="material">{['plastic', 'glass', 'metal', 'paper', 'organic', 'e_waste'].map(item => <option key={item} value={item}>{human(item)}</option>)}</select></label>
    <label>Weighing time<input name="measured" type="datetime-local" step="1" defaultValue={localInputNow()} required /></label>
    <label>Dataset<select name="dataset"><option value="operational">Operational</option><option value="demo">Demo records</option></select></label>
    <label className="check"><input type="checkbox" required /> I confirm that the facility accepted this net mass.</label>
    {issue && <p role="alert" className="error">{issue}</p>}
    <button className="button" disabled={busy || working}>Submit receipt</button>
  </form>
}

function ReviewForm({ site, mutate, busy, target }: { site: Site; mutate: Mutation; busy: boolean; target: string }) {
  return <form className="action-form" onSubmit={event => {
    const form = values(event)
    void mutate(target, { revision: site.revision, reason: text(form, 'reason'),
      accepted: target === 'complete' || form.get('decision') === 'approve',
      ...(target === 'cleanup/review' ? { same_scene: form.has('scene'), waste_reduced: form.has('reduced') } : {}),
    })
  }}>
    <h3><ClipboardCheck size={19} /> {target === 'complete' ? 'Close recovery' : target === 'cleanup/review' ? 'Review cleanup' : 'Review receipt'}</h3>
    {target !== 'complete' && <label>Decision<select name="decision" required defaultValue=""><option value="">Select</option><option value="approve">Approve</option><option value="reject">Reject</option></select></label>}
    {target === 'cleanup/review' && <><label className="check"><input type="checkbox" name="scene" /> Same scene confirmed</label><label className="check"><input type="checkbox" name="reduced" /> Reduced waste confirmed</label></>}
    <label>Review reason<input name="reason" minLength={3} maxLength={500} required /></label>
    <button className="button" disabled={busy}>{target === 'complete' ? 'Close recovery' : 'Record review'}</button>
  </form>
}
