import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { requested, stubApi } from '../test/catalogue-api'
import { useDepartments } from './departments'

vi.mock('../lib/supabase', async () => {
  const { fakeSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(null) }
})

const MINUTE_MS = 60_000

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  stubApi()
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('useDepartments', () => {
  it('fetches again only once the data is 5 minutes old', async () => {
    const client = new QueryClient()
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    )
    async function visit() {
      const hook = renderHook(() => useDepartments(), { wrapper })
      await waitFor(() => {
        expect(hook.result.current.isFetching).toBe(false)
        expect(hook.result.current.data).toBeTruthy()
      })
      hook.unmount()
    }

    await visit()
    vi.setSystemTime(Date.now() + 4 * MINUTE_MS)
    await visit()
    expect(requested('/api/departments')).toHaveLength(1)

    vi.setSystemTime(Date.now() + 2 * MINUTE_MS)
    await visit()
    expect(requested('/api/departments')).toHaveLength(2)
  })
})
