import { describe, expect, it } from 'vitest'
import { isAnalyticsSummary } from './analytics-guards'
import { isDepartmentList, isProduct, isProductPage, isSearchResponse, isWaitlistEntry } from './guards'

const product = {
  id: 'p1',
  title: 'Oak shelf',
  image_url: 'https://img.test/p1.jpg',
  card_image_url: 'https://img.test/p1-card.jpg',
  price_cents: 4999,
  inventory_count: 3,
  is_mine: false,
  brand: null,
  category: 'shelf',
  colour: 'brown',
  created_at: '2026-01-01T00:00:00Z',
  description: null,
  details: null,
  material: 'oak',
  shape: null,
  source: 'abo',
  style: null,
  updated_at: '2026-01-01T00:00:00Z',
}

const search = {
  hits: [{ product, score: 0.5 }],
  parsed: { colour: 'brown' },
  relaxed: ['style'],
  trace_id: 't1',
}

const analytics = {
  cost_per_day: [{ day: '2026-01-01', task: 'parse', cost_microusd: 12 }],
  latency_p50_ms: 10,
  latency_p95_ms: 20,
  searches_per_day: [{ day: '2026-01-01', count: 4 }],
  top_zero_result_queries: [{ query_text: 'sofa', count: 2 }],
  zero_result_rate: 0.1,
}

const departments = { departments: [{ slug: 'decor', name: 'Decor', cover: product, items: [product] }] }

const entry = { id: 'u1', email: 'bish1@example.com', created_at: '2026-01-01T00:00:00Z' }

describe('guards accept real fixtures', () => {
  it('waitlist entry', () => { expect(isWaitlistEntry(entry)).toBe(true); })
  it('product', () => { expect(isProduct(product)).toBe(true); })
  it('product page', () => { expect(isProductPage({ items: [product], total: 1 })).toBe(true); })
  it('search response', () => { expect(isSearchResponse(search)).toBe(true); })
  it('analytics summary', () => { expect(isAnalyticsSummary(analytics)).toBe(true); })
  it('department list', () => { expect(isDepartmentList(departments)).toBe(true); })
})

describe('guards reject malformed bodies', () => {
  it('waitlist entry without an email or with a numeric id', () => {
    expect(isWaitlistEntry({ ...entry, email: undefined })).toBe(false)
    expect(isWaitlistEntry({ ...entry, id: 1 })).toBe(false)
    expect(isWaitlistEntry(null)).toBe(false)
  })
  it('product without id or with a string price', () => {
    expect(isProduct({ ...product, id: undefined })).toBe(false)
    expect(isProduct({ ...product, price_cents: '4999' })).toBe(false)
    expect(isProduct(null)).toBe(false)
  })
  it('product without a card image', () => {
    expect(isProduct({ ...product, card_image_url: undefined })).toBe(false)
  })
  it('product page with a bad item or no total', () => {
    expect(isProductPage({ items: [{}], total: 1 })).toBe(false)
    expect(isProductPage({ items: [product] })).toBe(false)
  })
  it('search response with bad hits or missing parsed', () => {
    expect(isSearchResponse({ ...search, hits: [{ score: 1 }] })).toBe(false)
    expect(isSearchResponse({ ...search, parsed: null })).toBe(false)
    expect(isSearchResponse({ ...search, relaxed: 'style' })).toBe(false)
  })
  it('analytics summary with a bad series or rate', () => {
    expect(isAnalyticsSummary({ ...analytics, cost_per_day: [{ day: 'x' }] })).toBe(false)
    expect(isAnalyticsSummary({ ...analytics, zero_result_rate: 'x' })).toBe(false)
  })
  it('department list with a bad shelf', () => {
    const [shelf] = departments.departments
    for (const bad of [{ slug: 1 }, { name: null }, { cover: {} }, { items: [{}] }, { items: undefined }]) {
      expect(isDepartmentList({ departments: [{ ...shelf, ...bad }] })).toBe(false)
    }
    expect(isDepartmentList({ departments: {} })).toBe(false)
  })
})
