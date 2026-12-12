import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { RequireAuth } from './require-auth'

const useSession = vi.fn()

vi.mock('../api/auth', () => ({ useSession: () => useSession() as unknown }))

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

afterEach(cleanup)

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

  it('renders the page for a signed-in visitor', () => {
    useSession.mockReturnValue({ session: { access_token: 't' }, loading: false })
    renderGuard()
    expect(screen.getByText('secret page')).toBeTruthy()
  })
})
