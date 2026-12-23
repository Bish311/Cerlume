import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, renderHook } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useBrowseSearch } from './use-browse-search'

const KEY = 'cerlume.browse'
const RESPONSE = { hits: [], parsed: {}, relaxed: [], trace_id: 'trace-bish1' }

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>
}

let fetchStub: ReturnType<typeof vi.fn>

beforeEach(() => {
  vi.useFakeTimers()
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  fetchStub = vi.fn().mockImplementation(() => Promise.resolve(Response.json(RESPONSE)))
  vi.stubGlobal('fetch', fetchStub)
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  sessionStorage.clear()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

async function pass(ms: number) {
  await act(() => vi.advanceTimersByTimeAsync(ms))
}

function filtersSent(call: number): unknown {
  const [, init] = fetchStub.mock.calls[call] as [string, { body: FormData }]
  return JSON.parse(init.body.get('filters') as string)
}

async function searched() {
  const hook = renderHook(() => useBrowseSearch(), { wrapper })
  act(() => {
    hook.result.current.setText('grey sofa')
  })
  act(() => {
    hook.result.current.submit()
  })
  await pass(10)
  expect(fetchStub).toHaveBeenCalledTimes(1)
  return hook
}

type Hook = Awaited<ReturnType<typeof searched>>

function choose(hook: Hook, field: 'colour' | 'material', value: string) {
  act(() => {
    hook.result.current.setFilter(field, value)
  })
}

describe('a filter change waits before it searches', () => {
  it('shows the value at once and sends one search 500 ms after the last change', async () => {
    const hook = await searched()
    choose(hook, 'colour', 'black')
    expect(hook.result.current.query.filters.colour).toBe('black')
    await pass(300)
    choose(hook, 'colour', 'white')
    await pass(300)
    choose(hook, 'colour', 'brown')
    await pass(499)
    expect(fetchStub).toHaveBeenCalledTimes(1)
    await pass(1)
    expect(fetchStub).toHaveBeenCalledTimes(2)
    expect(filtersSent(1)).toEqual({ colour: 'brown' })
    await pass(5000)
    expect(fetchStub).toHaveBeenCalledTimes(2)
  })

  it('sends changes in several menus as one search', async () => {
    const hook = await searched()
    choose(hook, 'colour', 'black')
    await pass(200)
    choose(hook, 'material', 'wood')
    await pass(500)
    expect(fetchStub).toHaveBeenCalledTimes(2)
    expect(filtersSent(1)).toEqual({ colour: 'black', material: 'wood' })
  })

  it('leaves the saved search as it was until the search goes out', async () => {
    const hook = await searched()
    choose(hook, 'material', 'wood')
    expect(hook.result.current.submitted?.filters).toEqual({})
    await pass(500)
    expect(hook.result.current.submitted?.filters).toEqual({ material: 'wood' })
  })

  it('keeps the choice and sends nothing more after a submit', async () => {
    const hook = await searched()
    choose(hook, 'material', 'wood')
    act(() => {
      hook.result.current.submit()
    })
    await pass(5000)
    expect(fetchStub).toHaveBeenCalledTimes(2)
    expect(filtersSent(1)).toEqual({ material: 'wood' })
  })

  it('removes an item at once, keeps the choice and sends nothing more', async () => {
    const hook = await searched()
    choose(hook, 'material', 'wood')
    act(() => {
      hook.result.current.removeChip('colour')
    })
    await pass(0)
    expect(fetchStub).toHaveBeenCalledTimes(2)
    expect(filtersSent(1)).toEqual({ material: 'wood', colour: null })
    await pass(5000)
    expect(fetchStub).toHaveBeenCalledTimes(2)
  })

  it('sends nothing after a reset', async () => {
    const hook = await searched()
    choose(hook, 'material', 'wood')
    act(() => {
      hook.result.current.reset()
    })
    await pass(5000)
    expect(fetchStub).toHaveBeenCalledTimes(1)
    expect(sessionStorage.getItem(KEY)).toBeNull()
  })

  it('sends nothing once the page is gone', async () => {
    const hook = await searched()
    choose(hook, 'material', 'wood')
    hook.unmount()
    await pass(5000)
    expect(fetchStub).toHaveBeenCalledTimes(1)
  })
})
