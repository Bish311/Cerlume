import { act, cleanup, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ADMIN_SESSION, fakeSupabase, liveSupabase } from '../test/fake-supabase'
import { renderApp } from '../test/render-app'
import { emit } from '../test/search-app'
import { PAGES, PRIVATE, PUBLIC, fetchStub, hold, listingCount, release, resetApi } from '../test/signed-api'

vi.mock('../lib/supabase', async () => {
  const { liveSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => liveSupabase.current, sendCode: vi.fn(), verifyCode: vi.fn() }
})

const OTHER_ADMIN = { access_token: 'jwt-other', user: { id: 'other-id', app_metadata: { role: 'admin' } } }
let router: ReturnType<typeof renderApp>

function open(session: unknown, path: string) {
  liveSupabase.current = fakeSupabase(session)
  router = renderApp(path)
}

async function go(path: string) {
  await act(() => router.navigate(path))
}

async function settle() {
  await act(() => new Promise((resolve) => setTimeout(resolve, 30)))
}

beforeEach(() => {
  resetApi()
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  vi.stubGlobal('fetch', fetchStub)
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('when the session ends', () => {
  it.each(PAGES)('does not show the %s to the next user', async (_name, path, text) => {
    open(ADMIN_SESSION, path)
    await screen.findByText(text)
    emit('SIGNED_OUT', null)
    await screen.findByRole('heading', { name: 'Sign in' })
    hold()
    emit('SIGNED_IN', OTHER_ADMIN)
    await go(path)
    await settle()
    expect(screen.queryByText(text)).toBeNull()
  })

  it.each(PAGES)('takes the %s off screen when another user takes over', async (_name, path, text) => {
    open(ADMIN_SESSION, path)
    await screen.findByText(text)
    hold()
    emit('SIGNED_IN', OTHER_ADMIN)
    await settle()
    expect(screen.queryByText(text)).toBeNull()
    await act(async () => {
      release()
      await Promise.resolve()
    })
    expect(await screen.findByText(text)).toBeTruthy()
  })

  it('does not keep an answer that arrives after sign out', async () => {
    hold()
    open(ADMIN_SESSION, '/dashboard')
    await settle()
    emit('SIGNED_OUT', null)
    await act(async () => {
      release()
      await new Promise((resolve) => setTimeout(resolve, 30))
    })
    emit('SIGNED_IN', OTHER_ADMIN)
    await go('/dashboard')
    await settle()
    expect(screen.queryByText(PRIVATE.title)).toBeNull()
  })

  it('replaces a private product page with not found', async () => {
    open(ADMIN_SESSION, '/p/p1')
    await screen.findByRole('heading', { name: PRIVATE.title })
    emit('SIGNED_OUT', null)
    expect(await screen.findByText('Product not found')).toBeTruthy()
    expect(screen.queryByText(PRIVATE.title)).toBeNull()
  })

  it('loads a public listing again without the session', async () => {
    open(ADMIN_SESSION, '/all')
    await screen.findByText(PRIVATE.title)
    emit('SIGNED_OUT', null)
    await settle()
    expect(screen.queryByText(PRIVATE.title)).toBeNull()
    expect(screen.getByText(PUBLIC.title)).toBeTruthy()
  })

  it('fetches nothing again on first load, sign in or a new token', async () => {
    open(null, '/all')
    await screen.findByText(PUBLIC.title)
    emit('SIGNED_IN', ADMIN_SESSION)
    emit('TOKEN_REFRESHED', { ...ADMIN_SESSION, access_token: 'jwt-admin-2' })
    await settle()
    expect(listingCount()).toBe(1)
    expect(screen.getByText(PUBLIC.title)).toBeTruthy()
  })
})
