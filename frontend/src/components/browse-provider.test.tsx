import { cleanup, renderHook, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useBrowse } from '../lib/browse-context'
import { DEMO_SESSION } from '../test/fake-supabase'
import {
  TITLE,
  FOUND,
  SIGN_IN_REQUIRED,
  start,
  deferred,
  submit,
  searched,
  searchCount,
  follow,
  emit,
  expectCleared,
  expectKept,
} from '../test/search-app'

vi.mock('../lib/supabase', async () => {
  const { liveSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => liveSupabase.current, sendCode: vi.fn(), verifyCode: vi.fn() }
})

beforeEach(() => {
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('BrowseProvider across pages', () => {
  it('keeps the results on the way to chat and back without searching again', async () => {
    await searched(null)
    follow('Chat')
    expect(screen.queryByText(TITLE)).toBeNull()
    follow('Cerlume')
    expectKept()
    expect(searchCount()).toBe(1)
  })

  it('closes the sign-in prompt when the visitor goes to sign in', async () => {
    start(null, () => Promise.resolve(Response.json(SIGN_IN_REQUIRED, { status: 401 })))
    submit('grey sofa')
    await screen.findByRole('dialog')
    follow('Sign in')
    expect(screen.getByRole('heading', { name: 'Sign in' })).toBeTruthy()
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('does not open the prompt over the sign-in form for a late rejection', async () => {
    const late = deferred()
    start(null, late.answer)
    submit('grey sofa')
    await waitFor(() => {
      expect(searchCount()).toBe(1)
    })
    follow('Dashboard')
    await late.arrive(Response.json(SIGN_IN_REQUIRED, { status: 401 }))
    expect(screen.getByRole('heading', { name: 'Sign in' })).toBeTruthy()
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('rejects useBrowse outside the provider', () => {
    expect(() => renderHook(() => useBrowse())).toThrow('useBrowse needs a BrowseProvider')
  })
})

describe('BrowseProvider with a search still running at sign out', () => {
  it('neither shows nor saves the late result', async () => {
    const late = deferred()
    start(DEMO_SESSION, late.answer)
    submit('grey sofa')
    await waitFor(() => {
      expect(searchCount()).toBe(1)
    })
    emit('SIGNED_OUT', null)
    await late.arrive(Response.json(FOUND))
    expectCleared()
  })

  it('does not open the sign-in prompt for the late error', async () => {
    const late = deferred()
    start(DEMO_SESSION, late.answer)
    submit('grey sofa')
    await waitFor(() => {
      expect(searchCount()).toBe(1)
    })
    emit('SIGNED_OUT', null)
    await late.arrive(Response.json(SIGN_IN_REQUIRED, { status: 401 }))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(screen.queryByRole('alert')).toBeNull()
    expectCleared()
  })
})
