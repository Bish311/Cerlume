import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useBrowseSearch } from './use-browse-search'

const KEY = 'cerlume.browse'
const RESPONSE = { hits: [], parsed: { colour: 'grey' }, relaxed: [], trace_id: 'trace-bish1' }

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>
}

function lastForm(stub: ReturnType<typeof vi.fn>): FormData {
  const call = stub.mock.calls.at(-1) as [string, { body: FormData }]
  return call[1].body
}

let fetchStub: ReturnType<typeof vi.fn>

beforeEach(() => {
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  fetchStub = vi.fn().mockImplementation(() => Promise.resolve(Response.json(RESPONSE)))
  vi.stubGlobal('fetch', fetchStub)
})

afterEach(() => {
  cleanup()
  sessionStorage.clear()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

async function searched() {
  const hook = renderHook(() => useBrowseSearch(), { wrapper })
  act(() => {
    hook.result.current.setText('grey sofa')
  })
  act(() => {
    hook.result.current.submit()
  })
  await waitFor(() => {
    expect(hook.result.current.search.isSuccess).toBe(true)
  })
  return hook
}

describe('useBrowseSearch restore', () => {
  it('restores text, filters, results and offset after a remount without a new request', async () => {
    const first = await searched()
    act(() => {
      first.result.current.removeChip('colour')
    })
    await waitFor(() => {
      expect(fetchStub).toHaveBeenCalledTimes(2)
    })
    await waitFor(() => {
      expect(first.result.current.search.isSuccess).toBe(true)
    })
    act(() => {
      first.result.current.setOffset(24)
    })
    first.unmount()
    fetchStub.mockClear()

    const second = renderHook(() => useBrowseSearch(), { wrapper })
    expect(second.result.current.query.text).toBe('grey sofa')
    expect(second.result.current.query.filters.colour).toBeNull()
    expect(second.result.current.query.cleared).toEqual(['colour'])
    expect(second.result.current.search.isIdle).toBe(false)
    expect(second.result.current.search.data).toEqual(RESPONSE)
    expect(second.result.current.offset).toBe(24)
    await new Promise((resolve) => setTimeout(resolve, 50))
    expect(fetchStub).not.toHaveBeenCalled()
  })

  it('reruns a filter change after restore with the submitted text', async () => {
    const first = await searched()
    first.unmount()
    fetchStub.mockClear()

    const second = renderHook(() => useBrowseSearch(), { wrapper })
    act(() => {
      second.result.current.setFilter('material', 'wood')
    })
    await waitFor(() => {
      expect(fetchStub).toHaveBeenCalledTimes(1)
    })
    expect(lastForm(fetchStub).get('text')).toBe('grey sofa')
    expect(lastForm(fetchStub).get('filters')).toBe('{"material":"wood"}')
  })

  it('keeps restored image-only results when a filter changes and the image is gone', () => {
    sessionStorage.setItem(
      KEY,
      JSON.stringify({
        v: 1,
        query: { text: '', filters: {}, cleared: [] },
        submitted: { text: '', filters: {}, cleared: [] },
        response: RESPONSE,
        offset: 0,
      }),
    )
    const hook = renderHook(() => useBrowseSearch(), { wrapper })
    act(() => {
      hook.result.current.setFilter('material', 'wood')
    })
    expect(fetchStub).not.toHaveBeenCalled()
    expect(hook.result.current.search.data).toEqual(RESPONSE)
    expect(hook.result.current.query.filters.material).toBe('wood')
  })

  it('clears the saved state on reset', async () => {
    const hook = await searched()
    expect(sessionStorage.getItem(KEY)).not.toBeNull()
    act(() => {
      hook.result.current.reset()
    })
    expect(sessionStorage.getItem(KEY)).toBeNull()
    hook.unmount()
    const again = renderHook(() => useBrowseSearch(), { wrapper })
    expect(again.result.current.query.text).toBe('')
    expect(again.result.current.search.isIdle).toBe(true)
  })

  it.each([
    ['not json', '{oops'],
    ['an old version', JSON.stringify({ v: 0, query: { text: 'x', filters: {}, cleared: [] }, offset: 0 })],
    ['a bad shape', JSON.stringify({ v: 1, query: { text: 5 }, offset: 'a' })],
    ['a bad response', JSON.stringify({ v: 1, query: { text: 'x', filters: {}, cleared: [] }, response: { hits: 1 }, offset: 0 })],
  ])('ignores a corrupt saved value: %s', (_name, value) => {
    sessionStorage.setItem(KEY, value)
    const hook = renderHook(() => useBrowseSearch(), { wrapper })
    expect(hook.result.current.query.text).toBe('')
    expect(hook.result.current.search.isIdle).toBe(true)
    expect(hook.result.current.offset).toBe(0)
  })
})
