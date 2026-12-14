import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Product } from '../../api/types'
import { ADMIN_SESSION, DEMO_SESSION } from '../../test/fake-supabase'
import { ProductsPage } from './products-page'

let session: unknown = null

vi.mock('../../lib/supabase', async () => {
  const { fakeSupabase: build } = await import('../../test/fake-supabase')
  return { getSupabase: () => build(session) }
})

function product(id: string, title: string, createdBy: string | null): Product {
  return {
    id,
    source: 'upload',
    title,
    brand: null,
    price_cents: 129900,
    inventory_count: 3,
    image_url: 'http://localhost:8000/images/x.jpg',
    category: null,
    colour: null,
    material: null,
    style: null,
    shape: null,
    details: null,
    description: null,
    created_by: createdBy,
    created_at: '2026-12-12T10:00:00Z',
    updated_at: '2026-12-12T10:00:00Z',
    visibility: 'public',
  }
}

const ROWS = [product('p1', 'Bish1 own chair', 'demo-id'), product('p2', 'Bishwayan2 shelf', 'x')]
let fetchStub = vi.fn()

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/dashboard']}>
        <Routes>
          <Route path="/dashboard" element={<ProductsPage />} />
          <Route path="/login" element={<p>login page</p>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  fetchStub = vi.fn((_url: string, init?: RequestInit) =>
    Promise.resolve(
      init?.method === 'DELETE'
        ? new Response(null, { status: 204 })
        : Response.json({ items: ROWS, total: 2 }),
    ),
  )
  vi.stubGlobal('fetch', fetchStub)
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('ProductsPage', () => {
  it('disables delete while a delete is in flight', async () => {
    session = ADMIN_SESSION
    fetchStub = vi.fn((_url: string, init?: RequestInit) =>
      init?.method === 'DELETE'
        ? new Promise<Response>(() => undefined)
        : Promise.resolve(Response.json({ items: ROWS, total: 2 })),
    )
    vi.stubGlobal('fetch', fetchStub)
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: 'Delete Bish1 own chair' }))
    fireEvent.click(screen.getByRole('button', { name: 'Confirm delete' }))
    await vi.waitFor(() => {
      const buttons = screen.getAllByRole('button', { name: /^Delete/ })
      expect(buttons.every((button) => button.hasAttribute('disabled'))).toBe(true)
    })
  })

  it('sends a 401 on delete to the login page', async () => {
    session = ADMIN_SESSION
    const body = { error: 'unauthorized', message: 'invalid or expired token', trace_id: 't4' }
    fetchStub = vi.fn((_url: string, init?: RequestInit) =>
      Promise.resolve(
        init?.method === 'DELETE'
          ? Response.json(body, { status: 401 })
          : Response.json({ items: ROWS, total: 2 }),
      ),
    )
    vi.stubGlobal('fetch', fetchStub)
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: 'Delete Bish1 own chair' }))
    fireEvent.click(screen.getByRole('button', { name: 'Confirm delete' }))
    expect(await screen.findByText('login page')).toBeTruthy()
  })

  it('shows edit and delete only on the demo user own rows', async () => {
    session = DEMO_SESSION
    renderPage()
    expect(await screen.findByText('Bish1 own chair')).toBeTruthy()
    expect(screen.getAllByRole('link', { name: /^Edit/ })).toHaveLength(1)
    expect(screen.getAllByRole('button', { name: /^Delete/ })).toHaveLength(1)
    expect(screen.getByRole('link', { name: 'Edit Bish1 own chair' }).getAttribute('href')).toBe(
      '/dashboard/edit/p1',
    )
  })

  it('shows edit and delete on every row for an admin', async () => {
    session = ADMIN_SESSION
    renderPage()
    expect(await screen.findByText('Bishwayan2 shelf')).toBeTruthy()
    expect(screen.getAllByRole('link', { name: /^Edit/ })).toHaveLength(2)
    expect(screen.getAllByRole('button', { name: /^Delete/ })).toHaveLength(2)
  })

  it('deletes after confirmation and reloads the list', async () => {
    session = ADMIN_SESSION
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: 'Delete Bish1 own chair' }))
    fireEvent.click(screen.getByRole('button', { name: 'Confirm delete' }))
    await vi.waitFor(() => {
      expect(fetchStub).toHaveBeenCalledWith(
        'http://localhost:8000/api/products/p1',
        expect.objectContaining({ method: 'DELETE' }),
      )
      expect(fetchStub).toHaveBeenCalledTimes(3)
    })
  })
})
