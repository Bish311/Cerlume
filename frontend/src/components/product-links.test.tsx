import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Product } from '../api/types'
import { InlineProduct } from './inline-product'
import { ProductCard } from './product-card'

const PRODUCT: Product = {
  id: '6f1d3c1e-0000-4000-8000-000000000001',
  source: 'upload',
  title: 'Bish1 walnut lounge chair',
  brand: 'Bishwayan2 Works',
  price_cents: 129900,
  inventory_count: 3,
  image_url: 'http://localhost:8000/images/chair.jpg',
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

beforeEach(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(Response.json(PRODUCT))))
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('product links', () => {
  it('opens a product card in a new tab', () => {
    render(
      <MemoryRouter>
        <ProductCard product={PRODUCT} />
      </MemoryRouter>,
    )
    const link = screen.getByRole('link')
    expect(link.getAttribute('target')).toBe('_blank')
    expect(link.getAttribute('rel')).toBe('noopener noreferrer')
  })

  it('opens an inline chat product in a new tab', async () => {
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <MemoryRouter>
          <InlineProduct id={PRODUCT.id} />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    const link = await screen.findByRole('link')
    expect(link.getAttribute('target')).toBe('_blank')
    expect(link.getAttribute('rel')).toBe('noopener noreferrer')
  })
})
