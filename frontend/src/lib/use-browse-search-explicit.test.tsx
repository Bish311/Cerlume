import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useBrowseSearch } from './use-browse-search'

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

function image(): File {
  return new File(['x'], 'sofa.jpg', { type: 'image/jpeg' })
}

describe('useBrowseSearch explicit search', () => {
  it('sends no request when an image is chosen, then one on submit', async () => {
    const hook = renderHook(() => useBrowseSearch(), { wrapper })
    const file = image()
    act(() => {
      hook.result.current.setImage(file)
    })
    await new Promise((resolve) => setTimeout(resolve, 50))
    expect(fetchStub).not.toHaveBeenCalled()
    act(() => {
      hook.result.current.submit()
    })
    await waitFor(() => {
      expect(fetchStub).toHaveBeenCalledTimes(1)
    })
    expect(lastForm(fetchStub).get('image')).toBeInstanceOf(File)
  })

  it('reruns a filter change with the submitted text and keeps the edit', async () => {
    const hook = await searched()
    act(() => {
      hook.result.current.setText('blue sofa')
    })
    act(() => {
      hook.result.current.setFilter('material', 'wood')
    })
    await waitFor(() => {
      expect(fetchStub).toHaveBeenCalledTimes(2)
    })
    const form = lastForm(fetchStub)
    expect(form.get('text')).toBe('grey sofa')
    expect(form.get('filters')).toBe('{"material":"wood"}')
    expect(hook.result.current.query.text).toBe('blue sofa')
  })

  it('reruns a filter change with the submitted image, not an unsubmitted one', async () => {
    const hook = await searched()
    act(() => {
      hook.result.current.setImage(image())
    })
    act(() => {
      hook.result.current.setFilter('material', 'wood')
    })
    await waitFor(() => {
      expect(fetchStub).toHaveBeenCalledTimes(2)
    })
    expect(lastForm(fetchStub).get('image')).toBeNull()
  })

  it('only updates the form when a filter changes before any submit', async () => {
    const hook = renderHook(() => useBrowseSearch(), { wrapper })
    act(() => {
      hook.result.current.setText('grey sofa')
    })
    act(() => {
      hook.result.current.setFilter('colour', 'grey')
    })
    await new Promise((resolve) => setTimeout(resolve, 50))
    expect(fetchStub).not.toHaveBeenCalled()
    expect(hook.result.current.query.filters.colour).toBe('grey')
  })

  it('sends the pending filters with the first submit', async () => {
    const hook = renderHook(() => useBrowseSearch(), { wrapper })
    act(() => {
      hook.result.current.setText('grey sofa')
    })
    act(() => {
      hook.result.current.setFilter('colour', 'grey')
    })
    act(() => {
      hook.result.current.submit()
    })
    await waitFor(() => {
      expect(fetchStub).toHaveBeenCalledTimes(1)
    })
    expect(lastForm(fetchStub).get('filters')).toBe('{"colour":"grey"}')
  })

  it('clears the image error when a search runs and on reset', () => {
    const hook = renderHook(() => useBrowseSearch(), { wrapper })
    const big = image()
    Object.defineProperty(big, 'size', { value: 11 * 1024 * 1024 })
    act(() => {
      hook.result.current.setImage(big)
    })
    expect(hook.result.current.imageError).not.toBeNull()
    act(() => {
      hook.result.current.submit()
    })
    expect(hook.result.current.imageError).toBeNull()
    act(() => {
      hook.result.current.setImage(big)
    })
    act(() => {
      hook.result.current.reset()
    })
    expect(hook.result.current.imageError).toBeNull()
  })
})
