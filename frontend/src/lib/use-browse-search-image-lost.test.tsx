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

describe('useBrowseSearch restored without its image', () => {
  it('keeps image-only results and the saved pair unchanged when a filter changes and the image is gone', () => {
    sessionStorage.setItem(
      KEY,
      JSON.stringify({
        v: 3,
        query: { text: '', filters: {}, cleared: [] },
        submitted: { text: '', filters: {}, cleared: [], hadImage: true },
        response: RESPONSE,
      }),
    )
    const hook = renderHook(() => useBrowseSearch(), { wrapper })
    act(() => {
      hook.result.current.setFilter('material', 'wood')
    })
    expect(fetchStub).not.toHaveBeenCalled()
    expect(hook.result.current.search.data).toEqual(RESPONSE)
    expect(hook.result.current.imageError).toBe('Add the image again to apply filters')
    const saved = JSON.parse(sessionStorage.getItem(KEY) ?? '{}') as { submitted: { filters: object; hadImage: boolean } }
    expect(saved.submitted.filters).toEqual({})
    expect(saved.submitted.hadImage).toBe(true)
  })

  it('reruns text only and shows the hint when the image of a text and image search is gone', async () => {
    sessionStorage.setItem(
      KEY,
      JSON.stringify({
        v: 3,
        query: { text: 'grey sofa', filters: {}, cleared: [] },
        submitted: { text: 'grey sofa', filters: {}, cleared: [], hadImage: true },
        response: RESPONSE,
      }),
    )
    const hook = renderHook(() => useBrowseSearch(), { wrapper })
    act(() => {
      hook.result.current.setFilter('material', 'wood')
    })
    await waitFor(() => {
      expect(fetchStub).toHaveBeenCalledTimes(1)
    })
    const call = fetchStub.mock.calls.at(-1) as [string, { body: FormData }]
    expect(call[1].body.get('image')).toBeNull()
    expect(hook.result.current.imageError).toBe('Add the image again to apply filters')
  })
})

describe('useBrowseSearch waiting without its image', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  function changeTwoMenus(text: string) {
    const submitted = { text, filters: {}, cleared: [], hadImage: true }
    const query = { text, filters: {}, cleared: [] }
    sessionStorage.setItem(KEY, JSON.stringify({ v: 3, query, submitted, response: RESPONSE }))
    const hook = renderHook(() => useBrowseSearch(), { wrapper })
    act(() => {
      hook.result.current.setFilter('material', 'wood')
    })
    expect(hook.result.current.imageError).toBe('Add the image again to apply filters')
    act(() => {
      hook.result.current.setFilter('colour', 'black')
    })
    return hook
  }

  it('reruns the text alone once, with the hint shown before and after', async () => {
    const hook = changeTwoMenus('grey sofa')
    await act(() => vi.advanceTimersByTimeAsync(500))
    expect(fetchStub).toHaveBeenCalledTimes(1)
    const call = fetchStub.mock.calls.at(-1) as [string, { body: FormData }]
    expect(call[1].body.get('filters')).toBe('{"material":"wood","colour":"black"}')
    expect(hook.result.current.imageError).toBe('Add the image again to apply filters')
  })

  it('sends nothing for a photo search, however long the wait', async () => {
    changeTwoMenus('')
    await act(() => vi.advanceTimersByTimeAsync(5000))
    expect(fetchStub).not.toHaveBeenCalled()
  })
})
