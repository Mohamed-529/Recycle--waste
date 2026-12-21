import { useEffect, useRef, useState } from 'react'
import { MapPin, Search } from 'lucide-react'
import { api, message, point, type Features, type Point } from './api'
import { Coordinates, emptyLocation, Loading, Status } from './components'
import 'maplibre-gl/dist/maplibre-gl.css'

function MapCanvas({ center, features }: { center: Point; features: Features }) {
  const container = useRef<HTMLDivElement>(null)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    let disposed = false
    let map: import('maplibre-gl').Map | undefined
    void import('maplibre-gl').then(({ Map, NavigationControl }) => {
      if (disposed || !container.current) return
      map = new Map({
        container: container.current, center: center.coordinates, zoom: 11.5,
        attributionControl: false, dragRotate: false, pitchWithRotate: false, scrollZoom: false,
        style: { version: 8, sources: { reports: { type: 'geojson', data: features } }, layers: [
          { id: 'background', type: 'background', paint: { 'background-color': 'rgba(225,234,220,0.4)' } },
          { id: 'report-halo', source: 'reports', type: 'circle', paint: {
            'circle-radius': 17, 'circle-color': '#2b7757', 'circle-opacity': 0.18,
          } },
          { id: 'reports', source: 'reports', type: 'circle', paint: {
            'circle-radius': 7, 'circle-color': '#24584b', 'circle-stroke-color': '#ffffff', 'circle-stroke-width': 2,
          } },
        ] },
      })
      map.addControl(new NavigationControl({ showCompass: false }), 'top-right')
    }).catch(() => { if (!disposed) setFailed(true) })
    return () => { disposed = true; map?.remove() }
  }, [center, features])
  return <div className="map-surface" role="region" aria-label="Map of approximate report positions"><div ref={container} className="map-canvas" />
    <p className="map-legend">{failed ? 'Map unavailable. Use the results list.' : 'Approximate sites · No street basemap'}</p></div>
}

export function Hotspots({ token, signIn, onSite }: { token: string; signIn: () => void; onSite: (site: string) => void }) {
  const [location, setLocation] = useState(emptyLocation)
  const [radius, setRadius] = useState('1000')
  const [result, setResult] = useState<{ center: Point; features: Features }>()
  const [issue, setIssue] = useState('')
  const [busy, setBusy] = useState(false)
  async function search() {
    setIssue(''); setBusy(true)
    try {
      const center = point(location.lon, location.lat)
      const params = new URLSearchParams({ lon: String(center.coordinates[0]), lat: String(center.coordinates[1]), radius_m: radius })
      setResult({ center, features: await api<Features>('/api/sites/nearby?' + params, token) })
    } catch (failure) { setIssue(message(failure)) }
    finally { setBusy(false) }
  }
  return <div className="split">
    <section className="panel"><div className="section-head"><div><h2>Explore an area</h2><p>Search for waste sites near a location.</p></div></div>
      <form onSubmit={e => { e.preventDefault(); void search() }}>
        <Coordinates value={location} onChange={setLocation} />
        <label>Search radius<select value={radius} onChange={e => setRadius(e.target.value)}><option value="1000">1 km</option><option value="2500">2.5 km</option><option value="5000">5 km</option></select></label>
        {token ? <button className="button" disabled={busy}><Search size={17} />{busy ? 'Searching…' : 'Search hotspots'}</button> :
          <button className="button" type="button" onClick={signIn}>Sign in to search</button>}
      </form>
      {issue && <p className="error" role="alert">{issue}</p>}
      <h3>Site results</h3>
      {!result && !busy && <p className="muted">Search an area to see sites.</p>}
      {result && <div role="status">{result.features.features.length} sites found</div>}
      {result && <ul className="record-list">{result.features.features.map(feature => <li key={feature.id}><button onClick={() => onSite(feature.id)}><MapPin size={16} /><span>Site {feature.id.slice(0, 8)}</span><Status value={feature.properties.status} /></button></li>)}</ul>}
    </section>
    <section className="panel"><div className="section-head"><div><h2>Hotspot map</h2><p>Site positions are masked for privacy.</p></div></div>
      {busy && result && <p className="muted" role="status">Searching nearby sites…</p>}
      {result ? <MapCanvas center={result.center} features={result.features} /> : busy ? <Loading label="Searching nearby sites…" variant="media" /> : <div className="map-surface map-placeholder"><MapPin size={34} /><span>Search to display nearby sites.</span></div>}
    </section>
  </div>
}
