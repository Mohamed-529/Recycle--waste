import { useEffect, useState } from 'react'
import { Camera, LocateFixed } from 'lucide-react'
import { human, type Detection } from './api'

export function useObjectUrl(blob?: Blob) {
  const [url, setUrl] = useState('')
  useEffect(() => {
    if (!blob) { setUrl(''); return }
    const next = URL.createObjectURL(blob)
    setUrl(next)
    return () => URL.revokeObjectURL(next)
  }, [blob])
  return url
}

export function ImagePreview({ file, boxes = [] }: { file?: Blob; boxes?: Detection[] }) {
  const url = useObjectUrl(file)
  return url ? <div className="preview-image"><img src={url} alt="Selected waste evidence" />
    {boxes.map((box, index) => <span key={index} className="box" aria-hidden="true" style={{
      left: 100 * box.bbox[0] + '%', top: 100 * box.bbox[1] + '%',
      width: 100 * (box.bbox[2] - box.bbox[0]) + '%', height: 100 * (box.bbox[3] - box.bbox[1]) + '%',
    }} />)}
  </div> : <div className="image-placeholder"><Camera size={34} /><span>Choose an image to preview it here.</span></div>
}
export type LocationValues = { lon: string; lat: string; accuracy: string }
export const emptyLocation = { lon: '', lat: '', accuracy: '' }
export function Coordinates({ value, onChange, accuracy = false }: {
  value: LocationValues; onChange: (value: LocationValues) => void; accuracy?: boolean
}) {
  const [status, setStatus] = useState('')
  function locate() {
    if (!navigator.geolocation) { setStatus('Location unavailable. Enter coordinates manually.'); return }
    setStatus('Finding your location…')
    navigator.geolocation.getCurrentPosition(({ coords }) => {
      onChange({ lon: String(coords.longitude), lat: String(coords.latitude), accuracy: String(Math.ceil(coords.accuracy)) })
      setStatus('Coordinates filled. Review before submitting.')
    }, () => setStatus('Location unavailable. Enter coordinates manually.'), { timeout: 10000, enableHighAccuracy: true })
  }
  return <div>
    <div className="form-grid"><label>Longitude<input name="longitude" type="number" step="any" min="-180" max="180" value={value.lon} onChange={e => onChange({ ...value, lon: e.target.value })} /></label>
      <label>Latitude<input name="latitude" type="number" step="any" min="-90" max="90" value={value.lat} onChange={e => onChange({ ...value, lat: e.target.value })} /></label>
      {accuracy && <label>Accuracy (m)<input name="accuracy" type="number" step="any" min="1" max="1000" value={value.accuracy} onChange={e => onChange({ ...value, accuracy: e.target.value })} /></label>}</div>
    {accuracy && <><button type="button" className="button light small" onClick={locate}><LocateFixed size={16} /> Use my location</button><span className="muted location-status" role="status">{status}</span></>}
  </div>
}
export function Status({ value }: { value: string }) { return <span className="badge">{human(value)}</span> }

export function Loading({ label, variant = 'rows' }: { label: string; variant?: 'rows' | 'media' | 'metrics' }) {
  return <div className="loading" role="status">
    <span>{label}</span>
    <div className={'skeleton skeleton-' + variant} aria-hidden="true"><i /><i /><i /></div>
  </div>
}
