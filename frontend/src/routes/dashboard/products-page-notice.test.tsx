import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PRIVATE_UPLOAD_NOTICE } from '../../lib/private-notice'
import { DEMO_SESSION } from '../../test/fake-supabase'
import { makeProduct } from '../../test/product-fixture'
import { ProductsPage } from './products-page'

vi.mock('../../lib/supabase', async () => {
  const { fakeSupabase } = await import('../../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(DEMO_SESSION) }
})

const PRIVATE_ROW = makeProduct({ id: 'p1', title: 'Bish1 own chair', is_mine: true, visibility: 'private' })
const PUBLIC_ROW = makeProduct({ id: 'p2', title: 'Bishwayan2 shelf', is_mine: false, visibility: 'public' })

function renderWith(items: unknown[]) {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ items, total: items.length })))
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
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('ProductsPage private notice', () => {
  it('shows the nightly removal notice when the user has a private product', async () => {
    renderWith([PRIVATE_ROW, PUBLIC_ROW])
    await screen.findByText('Bish1 own chair')
    expect(screen.getByText(PRIVATE_UPLOAD_NOTICE)).toBeTruthy()
  })

  it('hides the notice when no product of the user is private', async () => {
    renderWith([PUBLIC_ROW])
    await screen.findByText('Bishwayan2 shelf')
    expect(screen.queryByText(PRIVATE_UPLOAD_NOTICE)).toBeNull()
  })
})
