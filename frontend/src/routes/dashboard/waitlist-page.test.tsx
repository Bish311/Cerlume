import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ADMIN_SESSION } from '../../test/fake-supabase'
import { WaitlistPage } from './waitlist-page'

vi.mock('../../lib/supabase', async () => {
  const { fakeSupabase } = await import('../../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(ADMIN_SESSION) }
})

const ENTRIES = [
  { id: 'u1', email: 'bish1@example.com', created_at: '2026-12-10T08:00:00Z' },
  { id: 'u2', email: 'bishwayan2@example.com', created_at: '2026-12-11T09:00:00Z' },
]

let approved = false
let empty = false
let stub = vi.fn<typeof fetch>()

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <WaitlistPage />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  approved = false
  empty = false
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  stub = vi.fn<typeof fetch>((_url, init) => {
    if (init?.method === 'POST') {
      approved = true
      return Promise.resolve(new Response(null, { status: 204 }))
    }
    return Promise.resolve(Response.json(empty ? [] : approved ? ENTRIES.slice(1) : ENTRIES))
  })
  vi.stubGlobal('fetch', stub)
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('WaitlistPage', () => {
  it('lists each pending email with its sign-up date', async () => {
    renderPage()
    expect(await screen.findByText('bish1@example.com')).toBeTruthy()
    expect(screen.getByText('Dec 10, 2026')).toBeTruthy()
    expect(screen.getByText('bishwayan2@example.com')).toBeTruthy()
    const headers = new Headers(stub.mock.calls[0]?.[1]?.headers)
    expect(headers.get('Authorization')).toBe('Bearer jwt-admin')
  })

  it('puts the table in a named region', async () => {
    renderPage()
    const region = await screen.findByRole('region', { name: 'Waitlist' })
    expect(within(region).getByRole('table')).toBeTruthy()
  })

  it('approves an account and drops its row', async () => {
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: 'Approve bish1@example.com' }))
    await vi.waitFor(() => {
      expect(screen.queryByText('bish1@example.com')).toBeNull()
    })
    expect(stub).toHaveBeenCalledWith(
      'http://localhost:8000/api/admin/waitlist/u1/approve',
      expect.objectContaining({ method: 'POST' }),
    )
    expect(screen.getByText('bishwayan2@example.com')).toBeTruthy()
  })

  it('shows the empty state when nobody is waiting', async () => {
    empty = true
    renderPage()
    expect(await screen.findByText('Nobody is waiting')).toBeTruthy()
  })

  it('shows the error state', async () => {
    const body = { error: 'forbidden', message: 'admin only', trace_id: 't9' }
    stub = vi.fn<typeof fetch>(() => Promise.resolve(Response.json(body, { status: 403 })))
    vi.stubGlobal('fetch', stub)
    renderPage()
    expect((await screen.findByRole('alert')).textContent).toContain('admin only')
  })

  it('shows an approve failure', async () => {
    const body = { error: 'not_found', message: 'no such account', trace_id: 't10' }
    stub = vi.fn<typeof fetch>((_url, init) =>
      Promise.resolve(
        init?.method === 'POST' ? Response.json(body, { status: 404 }) : Response.json(ENTRIES),
      ),
    )
    vi.stubGlobal('fetch', stub)
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: 'Approve bish1@example.com' }))
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toBe('Could not approve bish1@example.com: no such account')
    expect(alert.classList.contains('wrap-anywhere')).toBe(true)
  })

  it('shows (no email) for an account without an email', async () => {
    stub = vi.fn<typeof fetch>(() =>
      Promise.resolve(Response.json([{ id: 'u3', email: '', created_at: '2026-12-12T10:00:00Z' }])),
    )
    vi.stubGlobal('fetch', stub)
    renderPage()
    expect(await screen.findByText('(no email)')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Approve (no email)' })).toBeTruthy()
  })

  it('disables only the row that is being approved', async () => {
    stub = vi.fn<typeof fetch>((_url, init) =>
      init?.method === 'POST'
        ? new Promise<Response>(() => undefined)
        : Promise.resolve(Response.json(ENTRIES)),
    )
    vi.stubGlobal('fetch', stub)
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: 'Approve bish1@example.com' }))
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: 'Approve bish1@example.com' }).hasAttribute('disabled')).toBe(true)
    })
    expect(screen.getByRole('button', { name: 'Approve bishwayan2@example.com' }).hasAttribute('disabled')).toBe(false)
  })
})
