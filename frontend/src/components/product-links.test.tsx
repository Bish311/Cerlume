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

beforeEach(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(Response.json(PRODUCT))))
})

function renderCard(product: Product) {
  render(
    <MemoryRouter>
      <ProductCard product={product} />
    </MemoryRouter>,
  )
}

function renderInline() {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter>
        <InlineProduct id={PRODUCT.id} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('product links', () => {
  it('loads the small copy lazily on a card', () => {
    renderCard(PRODUCT)
    const photo = screen.getByRole('img')
    expect(photo.getAttribute('src')).toBe(PRODUCT.card_image_url)
    expect(photo.getAttribute('loading')).toBe('lazy')
  })

  it('loads the small copy lazily in chat', async () => {
    renderInline()
    const photo = await screen.findByRole('img')
    expect(photo.getAttribute('src')).toBe(PRODUCT.card_image_url)
    expect(photo.getAttribute('loading')).toBe('lazy')
  })

  it('opens a product card in a new tab', () => {
    renderCard(PRODUCT)
    const link = screen.getByRole('link')
    expect(link.getAttribute('target')).toBe('_blank')
    expect(link.getAttribute('rel')).toBe('noopener noreferrer')
  })

  it('opens an inline chat product in a new tab', async () => {
    renderInline()
    const link = await screen.findByRole('link')
    expect(link.getAttribute('target')).toBe('_blank')
    expect(link.getAttribute('rel')).toBe('noopener noreferrer')
  })
})

const BRANDED: Product = { ...PRODUCT, title: 'BishCo Oak Desk', brand: 'BishCo' }
const NAME_ONCE = /^BishCo Oak Desk\s*\$1,299\.00\s*\(opens in new tab\)$/

describe('product card', () => {
  it('shows the short title and names the link with the full title once', () => {
    renderCard(BRANDED)
    expect(screen.getByText('Oak Desk').getAttribute('aria-hidden')).toBe('true')
    expect(screen.getByRole('link', { name: NAME_ONCE })).toBeTruthy()
    expect(screen.queryByText('BishCo')).toBeNull()
  })

  it('blends the photo into a square tinted tile', () => {
    renderCard(BRANDED)
    const photo = screen.getByRole('img', { name: 'BishCo Oak Desk' })
    expect(photo.parentElement?.classList).toContain('aspect-square')
    expect(photo.parentElement?.classList).toContain('bg-tile')
    expect(photo.classList).toContain('object-contain')
    expect(photo.classList).toContain('mix-blend-multiply')
    expect(photo.classList).toContain('text-tile-ink')
  })

  it('says sold out next to the price', () => {
    renderCard({ ...PRODUCT, inventory_count: 0 })
    expect(screen.getByText('Sold out').parentElement?.textContent).toBe('$1,299.00 Sold out')
    expect(screen.queryByText('Bishwayan2 Works')).toBeNull()
  })

  it('gives an inline chat product the same name', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(Response.json(BRANDED))))
    renderInline()
    expect(await screen.findByRole('link', { name: NAME_ONCE })).toBeTruthy()
    expect(screen.getByText('Oak Desk')).toBeTruthy()
    expect(screen.getByRole('img', { name: 'BishCo Oak Desk' }).classList).toContain('mix-blend-multiply')
  })
})
