import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { DEMO_SESSION, WAITLISTED_SESSION } from '../test/fake-supabase'
import { RequireAuth } from './require-auth'

const APPROVED = {
  ...DEMO_SESSION,
  user: { ...DEMO_SESSION.user, id: WAITLISTED_SESSION.user.id },
}

const useSession = vi.fn()
const refreshSession = vi.fn()

vi.mock('../api/auth', async (actual) => ({
  ...(await actual<typeof import('../api/auth')>()),
  useSession: () => useSession() as unknown,
}))
vi.mock('../lib/supabase', () => ({ getSupabase: () => ({ auth: { refreshSession } }) }))

function Where() {
  const location = useLocation()
  return <p>{`at ${location.pathname}${location.search}`}</p>
}

const client = new QueryClient()

function guard() {
  return (
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/dashboard/upload?x=1']}>
        <Routes>
          <Route element={<RequireAuth />}>
            <Route path="/dashboard/upload" element={<p>secret page</p>} />
          </Route>
          <Route path="/login" element={<Where />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  )
}

function renderGuard() {
  return render(guard())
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
    refreshSession.mockResolvedValue({ data: { session: APPROVED }, error: null })
    renderGuard()
    expect(screen.queryByText('secret page')).toBeNull()
    expect(await screen.findByText('secret page')).toBeTruthy()
    expect(refreshSession).toHaveBeenCalledTimes(1)
  })

  it('keeps the page hidden when the refreshed token is still waitlisted', async () => {
    useSession.mockReturnValue({ session: WAITLISTED_SESSION, loading: false })
    refreshSession.mockResolvedValue({ data: { session: WAITLISTED_SESSION }, error: null })
    renderGuard()
    expect(await screen.findByRole('heading', { name: 'Account' })).toBeTruthy()
    expect(screen.queryByText('secret page')).toBeNull()
    expect(refreshSession).toHaveBeenCalledTimes(1)
  })

  it('leaves the dashboard on sign-out after a refresh let the user in', async () => {
    useSession.mockReturnValue({ session: WAITLISTED_SESSION, loading: false })
    refreshSession.mockResolvedValue({ data: { session: APPROVED }, error: null })
    const view = renderGuard()
    expect(await screen.findByText('secret page')).toBeTruthy()
    useSession.mockReturnValue({ session: null, loading: false })
    view.rerender(guard())
    expect(screen.getByText('at /login?next=%2Fdashboard%2Fupload%3Fx%3D1')).toBeTruthy()
  })

  it('fails the access check when the refresh takes longer than 10 seconds', async () => {
    vi.useFakeTimers()
    try {
      useSession.mockReturnValue({ session: WAITLISTED_SESSION, loading: false })
      refreshSession.mockReturnValue(new Promise(() => undefined))
      renderGuard()
      await act(async () => {
        await vi.advanceTimersByTimeAsync(9999)
      })
      expect(screen.queryByRole('alert')).toBeNull()
      await act(async () => {
        await vi.advanceTimersByTimeAsync(1)
      })
      expect(screen.getByRole('alert').textContent).toContain("Couldn't check your access.")
      expect(screen.queryByText('secret page')).toBeNull()
    } finally {
      vi.useRealTimers()
    }
  })

  it.each([
    ['resolves with an error', () => refreshSession.mockResolvedValue({ data: { session: null }, error: new Error('x') })],
    ['rejects', () => refreshSession.mockRejectedValue(new Error('offline'))],
  ])('shows an alert with Retry when the refresh %s', async (_name, arrange) => {
    useSession.mockReturnValue({ session: WAITLISTED_SESSION, loading: false })
    arrange()
    renderGuard()
    expect((await screen.findByRole('alert')).textContent).toContain("Couldn't check your access.")
    expect(screen.getByText("Couldn't check your access.").classList.contains('font-bold')).toBe(true)
    expect(screen.getByRole('alert').classList.contains('items-center')).toBe(false)
    expect(refreshSession).toHaveBeenCalledTimes(1)
    refreshSession.mockResolvedValue({ data: { session: APPROVED }, error: null })
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }))
    expect(await screen.findByText('secret page')).toBeTruthy()
    expect(refreshSession).toHaveBeenCalledTimes(2)
  })
})
