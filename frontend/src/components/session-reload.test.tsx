import { cleanup, fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ADMIN_SESSION, DEMO_SESSION, fakeSupabase, liveSupabase } from '../test/fake-supabase'
import { renderApp } from '../test/render-app'
import { KEY, TITLE, start, searched, searchBox, searchCount, emit, expectCleared, expectKept } from '../test/search-app'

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
  vi.restoreAllMocks()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

function reload(session: unknown) {
  cleanup()
  start(session)
}

function reloadStillLoading() {
  cleanup()
  const supabase = fakeSupabase(DEMO_SESSION)
  const listen = supabase.auth.onAuthStateChange
  let ready = false
  supabase.auth.onAuthStateChange = (listener) =>
    listen((event, session) => {
      if (ready) {
        listener(event, session)
      }
    })
  liveSupabase.current = supabase
  const requests = vi.fn((url: string) => Promise.resolve(Response.json(url ? { departments: [] } : {})))
  vi.stubGlobal('fetch', requests)
  renderApp('/')
  function arrive(session: unknown) {
    ready = true
    emit('INITIAL_SESSION', session)
  }
  return { arrive, requests }
}

describe('a saved search after a reload', () => {
  it.each([
    ['another user', ADMIN_SESSION],
    ['nobody', null],
  ])('is not restored for %s', async (_name, session) => {
    await searched(DEMO_SESSION)
    reload(session)
    expectCleared()
  })

  it('is restored for the same user without searching again', async () => {
    await searched(DEMO_SESSION)
    reload(DEMO_SESSION)
    expectKept()
    expect(searchCount()).toBe(0)
  })

  it('stays hidden until the session is known, then comes back', async () => {
    await searched(DEMO_SESSION)
    const before = sessionStorage.getItem(KEY)
    const { arrive, requests } = reloadStillLoading()
    expect(screen.getByText('Loading...')).toBeTruthy()
    expect(requests).not.toHaveBeenCalledWith(expect.stringContaining('/api/departments'), expect.anything())
    expect(searchBox().value).toBe('')
    expect(screen.queryByText(TITLE)).toBeNull()
    expect(sessionStorage.getItem(KEY)).toBe(before)
    arrive(DEMO_SESSION)
    expectKept()
  })

  it('does not overwrite what is typed while the session loads', async () => {
    await searched(DEMO_SESSION)
    const { arrive } = reloadStillLoading()
    fireEvent.change(searchBox(), { target: { value: 'blue lamp' } })
    arrive(DEMO_SESSION)
    expect(searchBox().value).toBe('blue lamp')
    expect(screen.queryByText(TITLE)).toBeNull()
  })

  it('does not come back after the logo is clicked while the session loads', async () => {
    await searched(DEMO_SESSION)
    const { arrive } = reloadStillLoading()
    fireEvent.click(screen.getByRole('link', { name: 'Cerlume' }))
    arrive(DEMO_SESSION)
    expectCleared()
  })

  it('returns to the scroll position once the results are on screen', async () => {
    await searched(DEMO_SESSION)
    cleanup()
    sessionStorage.setItem('react-router-scroll-positions', JSON.stringify({ '/': 900 }))
    const restored: boolean[] = []
    vi.spyOn(window, 'scrollTo').mockImplementation((_x, y) => {
      if (y === 900) {
        restored.push(screen.queryByText(TITLE) !== null)
      }
    })
    const { arrive } = reloadStillLoading()
    arrive(DEMO_SESSION)
    expect(restored).toEqual([true])
  })

  it('is restored signed out, and kept on sign in', async () => {
    await searched(null)
    reload(null)
    expectKept()
    emit('SIGNED_IN', DEMO_SESSION)
    expectKept()
  })

  it('belongs to the user who signed in after searching signed out', async () => {
    await searched(null)
    emit('SIGNED_IN', DEMO_SESSION)
    reload(ADMIN_SESSION)
    expectCleared()
  })

  it('is dropped when it was saved without an owner', () => {
    const query = { text: 'grey sofa', filters: {}, cleared: [] }
    sessionStorage.setItem(KEY, JSON.stringify({ v: 2, query }))
    start(DEMO_SESSION)
    expectCleared()
  })
})
