import { cleanup, renderHook, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { accessToken, useSession } from './auth'

const SESSION = { access_token: 'jwt-bish1', user: { id: 'u1' } }
const getSession = vi.fn()
const unsubscribe = vi.fn()
let emit: (event: string, session: unknown) => void = () => undefined

vi.mock('../lib/supabase', () => ({
  getSupabase: () => ({
    auth: {
      getSession,
      onAuthStateChange: (callback: typeof emit) => {
        emit = callback
        return { data: { subscription: { unsubscribe } } }
      },
    },
  }),
}))

beforeEach(() => {
  getSession.mockResolvedValue({ data: { session: SESSION } })
})

afterEach(() => {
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

describe('accessToken', () => {
  it('returns the current access token', async () => {
    expect(await accessToken()).toBe('jwt-bish1')
  })

  it('returns null when signed out', async () => {
    getSession.mockResolvedValue({ data: { session: null } })
    expect(await accessToken()).toBeNull()
  })
})
