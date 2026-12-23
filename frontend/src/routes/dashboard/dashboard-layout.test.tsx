import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ADMIN_SESSION, DEMO_SESSION } from '../../test/fake-supabase'
import { DashboardLayout } from './dashboard-layout'

let session: unknown = null

vi.mock('../../lib/supabase', async () => {
  const { fakeSupabase } = await import('../../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(session) }
})

function renderLayout() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={['/dashboard']}>
        <Routes>
          <Route path="/dashboard" element={<DashboardLayout />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

afterEach(cleanup)

describe('DashboardLayout', () => {
  it('offers Upload to an account with a role', () => {
    session = DEMO_SESSION
    renderLayout()
    expect(screen.getByRole('link', { name: 'Upload' })).toBeTruthy()
  })

  it('hides Upload from an account without a role', () => {
    session = { access_token: 't', user: { id: 'u', app_metadata: {} } }
    renderLayout()
    expect(screen.getByRole('link', { name: 'Products' })).toBeTruthy()
    expect(screen.queryByRole('link', { name: 'Upload' })).toBeNull()
  })

  it('hides Analytics from a demo account', () => {
    session = DEMO_SESSION
    renderLayout()
    expect(screen.queryByRole('link', { name: 'Analytics' })).toBeNull()
  })

  it('hides Waitlist from a demo account', () => {
    session = DEMO_SESSION
    renderLayout()
    expect(screen.queryByRole('link', { name: 'Waitlist' })).toBeNull()
  })

  it('offers Waitlist to an admin', () => {
    session = ADMIN_SESSION
    renderLayout()
    expect(screen.getByRole('link', { name: 'Waitlist' }).getAttribute('href')).toBe('/dashboard/waitlist')
  })

  it('lets the links wrap and marks the current page without relying on colour', () => {
    session = ADMIN_SESSION
    renderLayout()
    expect(screen.getByRole('navigation', { name: 'Dashboard' }).classList.contains('flex-wrap')).toBe(true)
    const current = screen.getByRole('link', { name: 'Products' })
    expect(current.getAttribute('aria-current')).toBe('page')
    expect(current.className).toContain('font-semibold underline')
    expect(screen.getByRole('link', { name: 'Upload' }).className).not.toContain('underline')
  })

  it('gives Sign out the height of the links on phones', () => {
    session = ADMIN_SESSION
    renderLayout()
    expect(screen.getByRole('button', { name: 'Sign out' }).classList.contains('max-sm:min-h-11')).toBe(true)
  })

  it('offers Analytics to an admin', () => {
    session = ADMIN_SESSION
    renderLayout()
    expect(screen.getByRole('link', { name: 'Analytics' })).toBeTruthy()
  })
})
