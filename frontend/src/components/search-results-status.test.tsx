import { cleanup, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { FOUND, deferred, reply, start, submit } from '../test/search-app'

vi.mock('../lib/supabase', async () => {
  const { liveSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => liveSupabase.current, sendCode: vi.fn(), verifyCode: vi.fn() }
})

beforeEach(() => {
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

function found(count: number) {
  const hits = Array.from({ length: count }, (_, index) => ({
    score: 0.9,
    product: { ...FOUND.hits[0]?.product, id: `p${String(index)}` },
  }))
  return { ...FOUND, hits }
}

async function run() {
  const late = deferred()
  start(null, late.answer)
  submit('grey sofa')
  const status = await screen.findByRole('status')
  return { late, status }
}

describe('the announced search result', () => {
  it.each([
    [2, '2 products found'],
    [1, '1 product found'],
    [0, 'No products matched your search'],
  ])('announces the loading text and then the outcome for %i hits', async (count, text) => {
    const { late, status } = await run()
    expect(status.textContent).toBe('Loading products')
    expect(status.className).toBe('sr-only')
    expect(screen.getAllByRole('status')).toHaveLength(1)
    await late.arrive(Response.json(found(count)))
    expect(screen.getAllByRole('status')).toEqual([status])
    expect(status.textContent).toBe(text)
  })

  it('says loading again between two searches with the same count', async () => {
    const late = deferred()
    let calls = 0
    start(null, () => {
      calls += 1
      return calls === 1 ? reply(found(2))() : late.answer()
    })
    submit('grey sofa')
    const status = await screen.findByText('2 products found')
    submit('grey lamp')
    await screen.findByText('Loading products')
    expect(status.textContent).toBe('Loading products')
    await late.arrive(Response.json(found(2)))
    expect(status.textContent).toBe('2 products found')
  })

  it('leaves a failure to the alert', async () => {
    const { late, status } = await run()
    await late.arrive(Response.json({ error: 'search_failed', message: 'Search is down', trace_id: 't1' }, { status: 500 }))
    expect(status.textContent).toBe('')
    expect(screen.getByRole('alert').textContent).toContain('Search is down')
  })
})
