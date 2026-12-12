import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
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
  }
}

const ROWS = [product('p1', 'Bish1 own chair', 'demo-id'), product('p2', 'Bishwayan2 shelf', 'x')]
let fetchStub = vi.fn()

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <ProductsPage />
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
