import { vi } from 'vitest'
import { makeProduct } from './product-fixture'

export const PRIVATE = makeProduct({ title: 'Bish1 private lamp', visibility: 'private' })
export const PUBLIC = makeProduct({ id: 'p2', title: 'Bish1 public chair' })
const SUMMARY = {
  searches_per_day: [{ day: '2026-12-10', count: 4 }],
  zero_result_rate: 0.25,
  latency_p50_ms: 25,
  latency_p95_ms: 38,
  cost_per_day: [],
  top_zero_result_queries: [{ query_text: 'bish1 teak bench', count: 3 }],
}
const WAITING = [{ id: 'u1', email: 'bishwayan2@example.com', created_at: '2026-12-10T08:00:00Z' }]
export const PAGES = [
  ['dashboard list', '/dashboard', PRIVATE.title],
  ['analytics', '/dashboard/analytics', 'bish1 teak bench'],
  ['waitlist', '/dashboard/waitlist', 'bishwayan2@example.com'],
] as const

let held = false
let late: (() => void)[] = []

export function hold() {
  held = true
}

export function release() {
  for (const arrive of late) {
    arrive()
  }
}

function answer(path: string, signedIn: boolean): Response {
  if (path === '/api/analytics/summary') return Response.json(SUMMARY)
  if (path === '/api/admin/waitlist') return Response.json(WAITING)
  if (path === '/api/departments') return Response.json({ departments: [] })
  if (path === '/api/products/p1') {
    const missing = { error: 'not_found', message: 'Product not found', trace_id: 'trace-bish1' }
    return signedIn ? Response.json(PRIVATE) : Response.json(missing, { status: 404 })
  }
  const items = signedIn ? [PRIVATE, PUBLIC] : [PUBLIC]
  return Response.json({ items, total: items.length })
}

function api(input: string, init?: RequestInit): Promise<Response> {
  const signedIn = new Headers(init?.headers).has('Authorization')
  const response = answer(new URL(input).pathname, signedIn)
  if (held && signedIn) {
    return new Promise((resolve) => {
      late.push(() => {
        resolve(response)
      })
    })
  }
  return Promise.resolve(response)
}

export const fetchStub = vi.fn(api)

export function listingCount(): number {
  let count = 0
  for (const [url] of fetchStub.mock.calls) {
    if (url.includes('/api/products')) {
      count += 1
    }
  }
  return count
}

export function resetApi() {
  held = false
  late = []
  fetchStub.mockClear()
}
