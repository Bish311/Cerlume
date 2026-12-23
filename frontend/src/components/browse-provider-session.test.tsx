import { cleanup, fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { loadSaved } from '../lib/browse-storage'
import { ADMIN_SESSION, DEMO_SESSION } from '../test/fake-supabase'
import { stubObjectUrls } from '../test/object-urls'
import {
  KEY,
  TITLE,
  FOUND,
  SIGN_IN_REQUIRED,
  start,
  searchBox,
  submit,
  searched,
  follow,
  go,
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

describe('BrowseProvider when the user changes', () => {
  it('clears the search on sign out and does not save it again', async () => {
    await searched(DEMO_SESSION)
    follow('Account')
    fireEvent.click(screen.getByRole('button', { name: 'Sign out' }))
    await screen.findByRole('heading', { name: 'Sign in' })
    expect(sessionStorage.getItem(KEY)).toBeNull()
    await go('/')
    expectCleared()
    follow('Chat')
    await go('/')
    expectCleared()
    fireEvent.change(searchBox(), { target: { value: 'blue lamp' } })
    expect(JSON.parse(sessionStorage.getItem(KEY) ?? 'null')).toEqual({
      v: 2,
      query: { text: 'blue lamp', filters: {}, cleared: [] },
    })
  })

  it('clears the search and the kept image when the session expires', async () => {
    start(DEMO_SESSION)
    stubObjectUrls()
    const file = new File(['x'], 'sofa.jpg', { type: 'image/jpeg' })
    fireEvent.change(screen.getByLabelText('Search with a photo'), { target: { files: [file] } })
    submit('grey sofa')
    await screen.findByText(TITLE)
    emit('SIGNED_OUT', null)
    expectCleared()
    expect(screen.queryByRole('img', { name: 'Your photo' })).toBeNull()
    const query = { text: 'grey sofa', filters: {}, cleared: [] }
    sessionStorage.setItem(KEY, JSON.stringify({ v: 2, query, submitted: { ...query, hadImage: true }, response: FOUND }))
    expect(loadSaved()?.query.image).toBeUndefined()
    expect(loadSaved()?.submitted?.imageLost).toBe(true)
  })

  it('clears the search when another user takes over', async () => {
    await searched(DEMO_SESSION)
    emit('SIGNED_IN', ADMIN_SESSION)
    expectCleared()
  })

  it('keeps the search on sign in from anonymous, then clears it on sign out', async () => {
    await searched(null)
    emit('SIGNED_IN', DEMO_SESSION)
    expectKept()
    emit('SIGNED_OUT', null)
    expectCleared()
  })

  it('keeps the search when the same user gets a new token', async () => {
    await searched(DEMO_SESSION)
    emit('TOKEN_REFRESHED', { access_token: 'jwt-demo-2', user: { ...DEMO_SESSION.user } })
    expectKept()
  })
})

describe('BrowseProvider after a rejected search', () => {
  async function signInAndGoHome() {
    emit('SIGNED_IN', DEMO_SESSION)
    await go('/')
    await screen.findByText('No products yet')
    expect(screen.queryByRole('alert')).toBeNull()
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(searchBox().value).toBe('grey sofa')
  }

  async function rejected() {
    start(null, () => Promise.resolve(Response.json(SIGN_IN_REQUIRED, { status: 401 })))
    submit('grey sofa')
    await screen.findByRole('dialog')
  }

  it('shows no error after signing in from the prompt', async () => {
    await rejected()
    follow('Sign in')
    await signInAndGoHome()
  })

  it('shows no error when the prompt was dismissed before signing in', async () => {
    await rejected()
    fireEvent.click(screen.getByRole('button', { name: 'Not now' }))
    follow('Account')
    await signInAndGoHome()
  })
})
