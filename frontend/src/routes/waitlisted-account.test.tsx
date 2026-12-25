import { cleanup, fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { fakeSupabase, liveSupabase, WAITLISTED_SESSION } from '../test/fake-supabase'
import { renderApp } from '../test/render-app'

vi.mock('../lib/supabase', async () => {
  const fake = await import('../test/fake-supabase')
  return { getSupabase: () => fake.liveSupabase.current, sendCode: vi.fn(), verifyCode: vi.fn() }
})

const EMAIL = 'bish1@example.com'
const NAMED = { ...WAITLISTED_SESSION, user: { ...WAITLISTED_SESSION.user, email: EMAIL } }

function open(path: string, session: unknown = NAMED, failure: Error | null = null) {
  const supabase = fakeSupabase(session, () => {
    if (!failure) {
      supabase.emit('SIGNED_OUT', null)
    }
    return Promise.resolve({ error: failure })
  })
  Object.assign(supabase.auth, { refreshSession: () => Promise.resolve({ data: { session }, error: null }) })
  liveSupabase.current = supabase
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(Response.json({ departments: [] }))))
  return renderApp(path)
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('waitlisted account page', () => {
  it.each(['/dashboard', '/dashboard/upload', '/dashboard/analytics'])(
    'names the account and offers sign out on %s',
    async (path) => {
      open(path)
      expect(await screen.findByRole('heading', { level: 1, name: 'Account' })).toBeTruthy()
      await waitFor(() => {
        expect(document.title).toBe('Account - Cerlume')
      })
      expect(screen.getByText(`Signed in as ${EMAIL}`)).toBeTruthy()
      expect(screen.getByRole('button', { name: 'Sign out' })).toBeTruthy()
      expect(screen.getAllByText(/on the waitlist/)).toHaveLength(1)
      expect(screen.queryByRole('navigation', { name: 'Dashboard' })).toBeNull()
    },
  )

  it('leaves out the email line when there is no email', async () => {
    open('/dashboard', WAITLISTED_SESSION)
    expect(await screen.findByRole('button', { name: 'Sign out' })).toBeTruthy()
    expect(screen.queryByText(/Signed in as/)).toBeNull()
  })

  it('goes to the sign-in page after signing out', async () => {
    const router = open('/dashboard')
    fireEvent.click(await screen.findByRole('button', { name: 'Sign out' }))
    expect(await screen.findByRole('heading', { level: 1, name: 'Sign in' })).toBeTruthy()
    expect(router.state.location.pathname).toBe('/login')
    expect(router.state.location.search).toBe('?next=%2Fdashboard')
  })

  it('says why sign out failed and stays', async () => {
    open('/dashboard', NAMED, new Error('network down'))
    fireEvent.click(await screen.findByRole('button', { name: 'Sign out' }))
    expect((await screen.findByRole('alert')).textContent).toBe('Could not sign out: network down')
    expect(screen.getByRole('heading', { level: 1, name: 'Account' })).toBeTruthy()
  })
})
