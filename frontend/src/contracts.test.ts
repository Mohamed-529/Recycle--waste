import { createHash } from 'node:crypto'
import { describe, expect, it } from 'vitest'
import { digest, imageData, imageError, point, write, type Site } from './api'
import { nextStates, timestamp } from './operations'

describe('UI request contracts', () => {
  it('validates coordinates in GeoJSON order', () => {
    expect(point('72.4', '26.1').coordinates).toEqual([72.4, 26.1])
    for (const pair of [['', '1'], ['181', '0'], ['0', '91'], ['NaN', '0']]) {
      expect(() => point(pair[0], pair[1])).toThrow()
    }
  })
  it('checks image type and size, and hashes the original bytes', async () => {
    const file = new File(['abc'], 'photo.png', { type: 'image/png' })
    expect(imageError(file)).toBe('')
    expect(imageError(new File([], 'x.png', { type: 'image/png' }))).toMatch(/8 MiB/)
    expect(imageError(new File(['x'], 'x.txt', { type: 'text/plain' }))).toMatch(/JPEG/)
    expect(await digest(file)).toBe(createHash('sha256').update('abc').digest('hex'))
    expect(imageData(file, { revision: 2 }).get('metadata')).toBe('{"revision":2}')
  })
  it('uses the caller retry key for JSON and multipart', () => {
    const plain = write('PATCH', 'request-1', { revision: 4 })
    expect(new Headers(plain.headers).get('Idempotency-Key')).toBe('request-1')
    expect(plain.body).toBe('{"revision":4}')
    const upload = write('POST', 'request-1', new FormData())
    expect(new Headers(upload.headers).has('Content-Type')).toBe(false)
  })
  it('offers only role-specific transitions and validates dates', () => {
    const site: Site = { site_id: 'site', revision: 1, status: 'ASSIGNED', collector_id: 'assigned', facility_id: 'facility' }
    expect(nextStates(site, 'collector', 'assigned')).toEqual(['ACCEPTED'])
    expect(nextStates(site, 'collector', 'different')).toEqual([])
    expect(nextStates(site, 'dispatcher', 'other')).toContain('NEEDS_REVIEW')
    expect(nextStates(site, 'verifier', 'other')).toEqual([])
    expect(timestamp('2026-12-20T14:00:00Z')).toBe('2026-12-20T14:00:00.000Z')
    expect(() => timestamp('')).toThrow()
  })
})
