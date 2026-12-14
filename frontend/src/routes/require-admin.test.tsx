import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ADMIN_SESSION, DEMO_SESSION } from '../test/fake-supabase'
import { RequireAdmin } from './require-admin'

let session: unknown = null

vi.mock('../lib/supabase', async () => {
  const { fakeSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(session) }
})

function renderGuard() {
  render(
    <MemoryRouter initialEntries={['/dashboard/waitlist']}>
      <Routes>
        <Route element={<RequireAdmin />}>
          <Route path="/dashboard/waitlist" element={<p>admin page</p>} />
        </Route>
        <Route path="/dashboard" element={<p>products page</p>} />
      </Routes>
    </MemoryRouter>,
  )
}

afterEach(cleanup)

describe('RequireAdmin', () => {
  it('renders the page for an admin', () => {
    session = ADMIN_SESSION
    renderGuard()
    expect(screen.getByText('admin page')).toBeTruthy()
  })

  it('sends a demo account back to the products page', () => {
    session = DEMO_SESSION
    renderGuard()
    expect(screen.getByText('products page')).toBeTruthy()
    expect(screen.queryByText('admin page')).toBeNull()
  })
})
