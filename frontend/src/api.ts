export type Role = 'reporter' | 'dispatcher' | 'collector' | 'recycler' | 'verifier'
export type Actor = { id: string; tenant: string; role: Role }
export type Session = { actor: Actor; assignees: Actor[] }
export type Point = { type: 'Point'; coordinates: [number, number] }
export type Site = {
  site_id: string; status: string; revision: number; collector_id: string | null; facility_id: string | null
  location?: Point
}
export type Feature = { type: 'Feature'; id: string; geometry: Point; properties: { status: string } }
export type Features = { type: 'FeatureCollection'; features: Feature[] }
export type Detection = { label: string; confidence: number; bbox: [number, number, number, number] }
export type Assessment = {
  material: string; recyclable: boolean | null; reason: string; advice: string
  policy_version: string | null; policy_source: string | null
  evidence: { detections: Detection[]; model_version: string; waste_present: boolean | null }
}
export type Report = { report_id: string; site_id: string; disposition: string }
export type Verification = {
  cleanup: { evidence_state: string; model_hint: string; before_count: number; after_count: number } | null
  receipt: { external_id: string; facility_id: string; material: string; gross_g: number; tare_g: number; net_g: number; receipt_state: string; evidence_sha256: string } | null
}
export type Impact = {
  measured_diverted_kg: string; verified_receipts: number; modeled_kg_co2e: string | null
  materials: { material: string; measured_diverted_kg: string; verified_receipts: number; estimate: {
    kg_co2e: string; low_kg_co2e: string; high_kg_co2e: string; factor: { version: string; region: string; baseline: string; alternative: string }
  } | null }[]
}

export class ApiError extends Error {
  constructor(public readonly status: number, message: string) { super(message) }
}

async function send(path: string, token: string, init: RequestInit = {}) {
  if (!path.startsWith('/api/') && path !== '/healthz') throw new Error('Invalid API path.')
  const headers = new Headers(init.headers)
  if (token) headers.set('Authorization', 'Bearer ' + token)
  const response = await fetch(path, { ...init, headers, cache: 'no-store', redirect: 'error' })
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    const fallback = response.status === 422 ? 'Check the values and try again.' : 'Request failed. Try again.'
    throw new ApiError(response.status, typeof data?.detail === 'string' ? data.detail : fallback)
  }
  return response
}
export async function api<T>(path: string, token = '', init?: RequestInit): Promise<T> {
  return (await send(path, token, init)).json() as Promise<T>
}
export async function photoPreview(path: string, token: string): Promise<Blob> {
  const response = await send(path, token)
  if (!response.headers.get('content-type')?.startsWith('image/jpeg')) throw new Error('Preview unavailable.')
  return response.blob()
}
export function write(method: 'POST' | 'PATCH', key: string, value: Record<string, unknown> | FormData): RequestInit {
  const headers = new Headers({ 'Idempotency-Key': key })
  if (value instanceof FormData) return { method, headers, body: value }
  headers.set('Content-Type', 'application/json')
  return { method, headers, body: JSON.stringify(value) }
}
export function imageData(file: File, metadata?: Record<string, unknown>) {
  const body = new FormData()
  body.set('image', file)
  if (metadata) body.set('metadata', JSON.stringify(metadata))
  return body
}
export async function digest(file: File) {
  const bytes = new Uint8Array(await crypto.subtle.digest('SHA-256', await file.arrayBuffer()))
  return Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('')
}
export function imageError(file: File) {
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) return 'Choose a JPEG, PNG or WebP image.'
  if (!file.size || file.size > 8 * 1024 * 1024) return 'Choose an image smaller than 8 MiB.'
  return ''
}
export function point(lon: string, lat: string): Point {
  const x = Number(lon), y = Number(lat)
  if (!lon.trim() || !lat.trim() || !Number.isFinite(x) || !Number.isFinite(y) || Math.abs(x) > 180 || Math.abs(y) > 90) {
    throw new Error('Enter a valid longitude and latitude.')
  }
  return { type: 'Point', coordinates: [x, y] }
}
export const human = (value: string) => value.toLowerCase().replaceAll('_', ' ')
export const message = (error: unknown) => error instanceof Error ? error.message : 'Something went wrong.'
