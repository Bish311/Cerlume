import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AnalyticsSummary } from '../../api/types'
import { AnalyticsPage } from './analytics-page'

const SUMMARY: AnalyticsSummary = {
  searches_per_day: [
    { day: '2026-12-10', count: 4 },
    { day: '2026-12-11', count: 2 },
  ],
  zero_result_rate: 0.25,
  latency_p50_ms: 25,
  latency_p95_ms: 38,
  cost_per_day: [{ day: '2026-12-10', task: 'enrich', cost_microusd: 700 }],
  top_zero_result_queries: [{ query_text: 'bish1 teak bench', count: 3 }],
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status })
}

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <AnalyticsPage token="bish1-token" />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('AnalyticsPage', () => {
  it('shows headline numbers, tables and bars', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(SUMMARY))
    vi.stubGlobal('fetch', fetchMock)
    renderPage()
    expect(await screen.findByText('25%')).toBeTruthy()
    expect(screen.getByText('38 ms')).toBeTruthy()
    expect(screen.getByText('bish1 teak bench')).toBeTruthy()
    expect(screen.getByText('$0.0007')).toBeTruthy()
    expect(screen.getAllByRole('progressbar')).toHaveLength(3)
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer bish1-token')
  })

  it('shows the empty state when nothing was logged', async () => {
    const empty: AnalyticsSummary = {
      ...SUMMARY,
      searches_per_day: [],
      cost_per_day: [],
      top_zero_result_queries: [],
    }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(empty)))
    renderPage()
    expect(await screen.findByText('No searches logged yet')).toBeTruthy()
  })

  it('shows the error state', async () => {
    const body = { error: 'unauthorized', message: 'missing bearer token', trace_id: 't-1' }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(body, 401)))
    renderPage()
    expect((await screen.findByRole('alert')).textContent).toContain('missing bearer token')
  })
})
