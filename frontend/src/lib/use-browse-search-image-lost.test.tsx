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
        v: 1,
        query: { text: '', filters: {}, cleared: [] },
        submitted: { text: '', filters: {}, cleared: [], hadImage: true },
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
    expect(hook.result.current.imageError).toBe('Add the image again to apply filters')
    const saved = JSON.parse(sessionStorage.getItem(KEY) ?? '{}') as { submitted: { filters: object; hadImage: boolean } }
    expect(saved.submitted.filters).toEqual({})
    expect(saved.submitted.hadImage).toBe(true)
  })

  it('reruns text only and shows the hint when the image of a text and image search is gone', async () => {
    sessionStorage.setItem(
      KEY,
      JSON.stringify({
        v: 1,
        query: { text: 'grey sofa', filters: {}, cleared: [] },
        submitted: { text: 'grey sofa', filters: {}, cleared: [], hadImage: true },
        response: RESPONSE,
        offset: 0,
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
