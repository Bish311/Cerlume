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

describe('useBrowseSearch', () => {
  it('removing a chip clears the field and nulls the explicit filter', async () => {
    const hook = await searched()
    act(() => {
      hook.result.current.removeChip('colour')
    })
    await waitFor(() => {
      expect(fetchStub).toHaveBeenCalledTimes(2)
    })
    const form = lastForm(fetchStub)
    expect(form.get('cleared')).toBe('["colour"]')
    expect(form.get('filters')).toBe('{"colour":null}')
    expect(hook.result.current.query.filters.colour).toBeNull()
  })

  it('keeps removed chips removed when the same text is submitted again', async () => {
    const hook = await searched()
    act(() => {
      hook.result.current.removeChip('colour')
    })
    act(() => {
      hook.result.current.submit()
    })
    await waitFor(() => {
      expect(fetchStub).toHaveBeenCalledTimes(3)
    })
    expect(lastForm(fetchStub).get('cleared')).toBe('["colour"]')
  })

  it.each([
    ['a trailing space', ['grey sofa ']],
    ['a letter typed and deleted', ['grey sofax', 'grey sofa']],
  ])('keeps removed chips removed after %s', async (_name, typed) => {
    const hook = await searched()
    act(() => {
      hook.result.current.removeChip('colour')
    })
    for (const text of typed) {
      act(() => {
        hook.result.current.setText(text)
      })
    }
    act(() => {
      hook.result.current.submit()
    })
    await waitFor(() => {
      expect(fetchStub).toHaveBeenCalledTimes(3)
    })
    expect(lastForm(fetchStub).get('cleared')).toBe('["colour"]')
  })

  it('keeps a waiting removal when a letter is typed before the next menu change', async () => {
    const hook = await searched()
    act(() => {
      hook.result.current.setFilter('colour', '')
    })
    act(() => {
      hook.result.current.setText('grey sofax')
    })
    act(() => {
      hook.result.current.setFilter('material', 'wood')
    })
    await waitFor(() => {
      expect(fetchStub).toHaveBeenCalledTimes(2)
    })
    expect(lastForm(fetchStub).get('cleared')).toBe('["colour"]')
  })

  it('resets removed chips once the text changes', async () => {
    const hook = await searched()
    act(() => {
      hook.result.current.removeChip('colour')
    })
    act(() => {
      hook.result.current.setText('blue sofa')
    })
    act(() => {
      hook.result.current.submit()
    })
    await waitFor(() => {
      expect(fetchStub).toHaveBeenCalledTimes(3)
    })
    expect(lastForm(fetchStub).get('cleared')).toBe('[]')
  })
})
