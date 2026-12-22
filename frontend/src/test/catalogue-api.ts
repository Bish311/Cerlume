import { vi } from 'vitest'
import { makeProduct } from './product-fixture'

const TOTAL = 60
const MAX_OFFSET = 10_000

function shelf(slug: string, name: string) {
  const cover = makeProduct({ title: `Bish1 ${name} cover` })
  return { slug, name, cover, items: [cover] }
}

const DEPARTMENTS = { departments: [shelf('shoes', 'Shoes'), shelf('bags', 'Bags')] }

function productsAnswer(url: URL): Response {
  const offset = Number(url.searchParams.get('offset'))
  if (offset > MAX_OFFSET) {
    const body = { error: 'validation_error', message: 'Offset is too large', trace_id: 'trace-bish1' }
    return Response.json(body, { status: 422 })
  }
  const title = `Bish1 ${url.searchParams.get('department') ?? 'any'} item at ${String(offset)}`
  const items = offset < TOTAL ? [makeProduct({ title })] : []
  return Response.json({ items, total: TOTAL })
}

export function stubApi(departments: () => Promise<Response> = () => Promise.resolve(Response.json(DEPARTMENTS))) {
  vi.stubGlobal(
    'fetch',
    vi.fn((input: string) => {
      const url = new URL(input)
      if (url.pathname === '/api/departments') return departments()
      return Promise.resolve(productsAnswer(url))
    }),
  )
}

export function requested(path: string): URL[] {
  const urls: URL[] = []
  for (const [input] of vi.mocked(fetch).mock.calls) {
    if (typeof input !== 'string') continue
    const url = new URL(input)
    if (url.pathname === path) {
      urls.push(url)
    }
  }
  return urls
}

export function lastParams(): Record<string, string> {
  return Object.fromEntries(requested('/api/products').at(-1)?.searchParams ?? [])
}
