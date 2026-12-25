import type { Product } from '../api/types'

export function makeProduct(overrides: Partial<Product> = {}): Product {
  return {
    id: 'p1',
    title: 'Bish1 walnut lamp',
    image_url: 'http://localhost:8000/images/lamp.jpg',
    card_image_url: 'http://localhost:8000/images/lamp-card.jpg',
    price_cents: 4500,
    inventory_count: 3,
    is_mine: false,
    brand: null,
    category: null,
    colour: null,
    created_at: '2026-01-01T00:00:00Z',
    description: null,
    details: null,
    material: null,
    shape: null,
    source: null,
    style: null,
    updated_at: '2026-01-01T00:00:00Z',
    visibility: 'public',
    ...overrides,
  }
}
