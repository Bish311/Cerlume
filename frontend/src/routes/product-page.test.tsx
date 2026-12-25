import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Product } from '../api/types'
import { ProductPage } from './product-page'

const PRODUCT: Product = {
  id: '6f1d3c1e-0000-4000-8000-000000000001',
  source: 'upload',
  title: 'Bish1 walnut lounge chair',
  brand: 'Bishwayan2 Works',
  price_cents: 129900,
  inventory_count: 3,
  image_url: 'http://localhost:8000/images/chair.jpg',
  card_image_url: 'http://localhost:8000/images/chair-card.jpg',
  category: 'armchair',
  colour: 'brown',
  material: 'wood',
  style: 'mid-century',
  shape: null,
  details: null,
  description: 'A low chair with a curved back.',
  is_mine: false,
  created_at: '2026-12-12T10:00:00Z',
  updated_at: '2026-12-12T10:00:00Z',
  visibility: 'public',
}

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/p/${PRODUCT.id}`]}>
        <Routes>
          <Route path="/p/:id" element={<ProductPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('ProductPage', () => {
  it('renders the product with image alt, price, attributes and description', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(PRODUCT)))
    renderPage()
    expect(await screen.findByRole('heading', { name: PRODUCT.title })).toBeTruthy()
    expect(screen.getByRole('img', { name: PRODUCT.title }).getAttribute('src')).toBe(
      PRODUCT.image_url,
    )
    expect(screen.getByText('$1,299.00')).toBeTruthy()
    expect(screen.getByText('armchair')).toBeTruthy()
    expect(screen.getByText('A low chair with a curved back.')).toBeTruthy()
  })

  it('shows the photo in the product tile without lazy loading, under the full title', async () => {
    const title = 'Bishwayan2 Works walnut lounge chair with a curved back and tapered legs'
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ ...PRODUCT, title })))
    renderPage()
    expect((await screen.findByRole('heading', { level: 1 })).textContent).toBe(title)
    const photo = screen.getByRole('img', { name: title })
    expect(photo.getAttribute('loading')).toBe('eager')
    expect(photo.parentElement?.className).toContain('bg-tile')
  })

  it('leaves out attributes whose value is other', async () => {
    const product = { ...PRODUCT, colour: 'other', material: 'other' }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(product)))
    renderPage()
    expect(await screen.findByText('armchair')).toBeTruthy()
    expect(screen.queryByText('other')).toBeNull()
    expect(screen.queryByText('Colour')).toBeNull()
    expect(screen.queryByText('Material')).toBeNull()
    expect(screen.getByText('3 in stock')).toBeTruthy()
  })

  it('links back to browsing', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(PRODUCT)))
    renderPage()
    const link = await screen.findByRole('link', { name: 'Back to browsing' })
    expect(link.getAttribute('href')).toBe('/')
  })

  it('shows Product not found for a 404', async () => {
    const body = { error: 'not_found', message: 'no such product', trace_id: 't1' }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(body, { status: 404 })))
    renderPage()
    expect(await screen.findByText('Product not found')).toBeTruthy()
  })

  it('shows Product not found for an invalid id', async () => {
    const body = { error: 'invalid_request', message: 'product_id: bad uuid', trace_id: 't2' }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(body, { status: 422 })))
    renderPage()
    expect(await screen.findByText('Product not found')).toBeTruthy()
  })
})
