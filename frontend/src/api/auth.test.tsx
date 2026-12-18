import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ConfigError } from '../lib/errors'
import { accessToken, useSession, useSignOut } from './auth'

const SESSION = { access_token: 'jwt-bish1', user: { id: 'u1' } }
const getSession = vi.fn()
const signOut = vi.fn()
const unsubscribe = vi.fn()
let emit: (event: string, session: unknown) => void = () => undefined
const config = { missing: false }

vi.mock('../lib/supabase', () => ({
  getSupabase: () => {
    if (config.missing) {
      throw new ConfigError('not configured')
    }
    return {
      auth: {
        getSession,
        signOut,
        onAuthStateChange: (callback: typeof emit) => {
          emit = callback
          return { data: { subscription: { unsubscribe } } }
        },
      },
    }
  },
}))

beforeEach(() => {
  getSession.mockResolvedValue({ data: { session: SESSION } })
})

afterEach(() => {
  config.missing = false
  cleanup()
  vi.clearAllMocks()
})

describe('useSession', () => {
  it('starts loading, then reports the session the subscription delivers', async () => {
    const { result, unmount } = renderHook(() => useSession())
    expect(result.current).toEqual({ session: null, loading: true })
    emit('INITIAL_SESSION', SESSION)
    await waitFor(() => {
      expect(result.current).toEqual({ session: SESSION, loading: false })
    })
    unmount()
    expect(unsubscribe).toHaveBeenCalledOnce()
  })
})

describe('useSession without supabase config', () => {
  it('reports signed out instead of crashing', async () => {
    config.missing = true
    const { result } = renderHook(() => useSession())
    await waitFor(() => {
      expect(result.current).toEqual({ session: null, loading: false })
    })
  })
})

describe('accessToken', () => {
  it('returns the current access token', async () => {
    expect(await accessToken()).toBe('jwt-bish1')
  })

  it('returns null when signed out', async () => {
    getSession.mockResolvedValue({ data: { session: null } })
    expect(await accessToken()).toBeNull()
  })
})

describe('useSignOut', () => {
  function setup() {
    const client = new QueryClient()
    const clear = vi.spyOn(client, 'clear')
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    )
    return { clear, ...renderHook(() => useSignOut(), { wrapper }) }
  }

  it('clears cached queries after a successful sign out', async () => {
    signOut.mockResolvedValue({ error: null })
    const { result, clear } = setup()
    result.current.mutate()
    await waitFor(() => {
      expect(clear).toHaveBeenCalledOnce()
    })
  })

  it('drops the saved browse search after a successful sign out', async () => {
    sessionStorage.setItem('cerlume.browse', '{"v":1}')
    signOut.mockResolvedValue({ error: null })
    const { result } = setup()
    result.current.mutate()
    await waitFor(() => {
      expect(sessionStorage.getItem('cerlume.browse')).toBeNull()
    })
  })

  it('fails and keeps the cache when sign out returns an error', async () => {
    signOut.mockResolvedValue({ error: new Error('network down') })
    const { result, clear } = setup()
    result.current.mutate()
    await waitFor(() => {
      expect(result.current.isError).toBe(true)
    })
    expect(clear).not.toHaveBeenCalled()
  })
})
