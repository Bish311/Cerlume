import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { DEMO_SESSION, WAITLISTED_SESSION } from '../test/fake-supabase'
import { RequireAuth } from './require-auth'

const useSession = vi.fn()
const refreshSession = vi.fn()

vi.mock('../api/auth', () => ({ useSession: () => useSession() as unknown }))
vi.mock('../lib/supabase', () => ({ getSupabase: () => ({ auth: { refreshSession } }) }))

function Where() {
  const location = useLocation()
  return <p>{`at ${location.pathname}${location.search}`}</p>
}

function renderGuard() {
  render(
    <MemoryRouter initialEntries={['/dashboard/upload?x=1']}>
      <Routes>
        <Route element={<RequireAuth />}>
          <Route path="/dashboard/upload" element={<p>secret page</p>} />
        </Route>
        <Route path="/login" element={<Where />} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  refreshSession.mockResolvedValue({ data: { session: null }, error: null })
})

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('RequireAuth', () => {
  it('redirects a signed-out visitor to login with next', () => {
    useSession.mockReturnValue({ session: null, loading: false })
    renderGuard()
    expect(screen.getByText('at /login?next=%2Fdashboard%2Fupload%3Fx%3D1')).toBeTruthy()
  })

  it('waits while the session is loading', () => {
    useSession.mockReturnValue({ session: null, loading: true })
    renderGuard()
    expect(screen.getByRole('status')).toBeTruthy()
    expect(screen.queryByText('secret page')).toBeNull()
  })

  it('renders the page for a signed-in visitor without refreshing', () => {
    useSession.mockReturnValue({ session: DEMO_SESSION, loading: false })
    renderGuard()
    expect(screen.getByText('secret page')).toBeTruthy()
    expect(refreshSession).not.toHaveBeenCalled()
  })

  it('refreshes a waitlisted token once and lets an approved user in', async () => {
    useSession.mockReturnValue({ session: WAITLISTED_SESSION, loading: false })
    refreshSession.mockResolvedValue({ data: { session: DEMO_SESSION }, error: null })
    renderGuard()
    expect(screen.queryByText('secret page')).toBeNull()
    expect(await screen.findByText('secret page')).toBeTruthy()
    expect(refreshSession).toHaveBeenCalledTimes(1)
  })

  it('shows the waitlist banner when the refreshed token is still waitlisted', async () => {
    useSession.mockReturnValue({ session: WAITLISTED_SESSION, loading: false })
    refreshSession.mockResolvedValue({ data: { session: WAITLISTED_SESSION }, error: null })
    renderGuard()
    expect(await screen.findByText("You're on the waitlist. We'll let you in soon.")).toBeTruthy()
    expect(screen.queryByText('secret page')).toBeNull()
    expect(refreshSession).toHaveBeenCalledTimes(1)
  })

  it('shows the banner and does not loop when the refresh fails', async () => {
    useSession.mockReturnValue({ session: WAITLISTED_SESSION, loading: false })
    refreshSession.mockRejectedValue(new Error('offline'))
    renderGuard()
    expect(await screen.findByText("You're on the waitlist. We'll let you in soon.")).toBeTruthy()
    expect(refreshSession).toHaveBeenCalledTimes(1)
  })
})
