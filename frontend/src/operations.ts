import type { Role, Site } from './api'

const dispatcher: Record<string, string[]> = {
  REPORTED: ['TRIAGED', 'NEEDS_REVIEW', 'REJECTED'],
  NEEDS_REVIEW: ['TRIAGED', 'REJECTED', 'CANCELLED'],
  TRIAGED: ['ASSIGNED', 'CANCELLED', 'REJECTED'],
  ASSIGNED: ['CANCELLED', 'NEEDS_REVIEW'],
  ACCEPTED: ['CANCELLED'],
  IN_TRANSIT: ['DISPUTED', 'CANCELLED'],
  COLLECTED: ['DISPUTED'], DELIVERED: ['DISPUTED'], RECEIPT_VERIFIED: ['DISPUTED'],
  DISPUTED: ['TRIAGED', 'CANCELLED'],
}
const collector: Record<string, string[]> = {
  ASSIGNED: ['ACCEPTED'], ACCEPTED: ['IN_TRANSIT'],
  IN_TRANSIT: ['COLLECTED', 'DISPUTED'], COLLECTED: ['DELIVERED', 'DISPUTED'], DELIVERED: ['DISPUTED'],
}
export function nextStates(site: Site, role: Role, actorId: string): string[] {
  if (role === 'dispatcher') return dispatcher[site.status] ?? []
  if (role === 'collector' && actorId === site.collector_id) return collector[site.status] ?? []
  return []
}
export const sitePath = (id: string) => '/api/sites/' + encodeURIComponent(id)
export function localInputNow(now = new Date()) {
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 19)
}
export function timestamp(input: string) {
  const parsed = new Date(input)
  if (!input || !Number.isFinite(parsed.valueOf())) throw new Error('Enter a valid date and time.')
  return parsed.toISOString()
}
