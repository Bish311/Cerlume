import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fetchMyProducts, fetchProduct, fetchProducts } from './products'
import { makeProduct } from '../test/product-fixture'

const getSession = vi.fn()

vi.mock('../lib/supabase', () => ({ getSupabase: () => ({ auth: { getSession } }) }))

let stub = vi.fn<typeof fetch>()

beforeEach(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  stub = vi.fn<typeof fetch>(() =>
    Promise.resolve(Response.json({ ...makeProduct(), items: [makeProduct()], total: 1 })),
  )
  vi.stubGlobal('fetch', stub)
})

afterEach(() => {
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

function sentAuthorization(): string | null {
  const init = stub.mock.calls[0]?.[1]
  return new Headers(init?.headers).get('Authorization')
}

describe('product reads', () => {
  it('send the session token for a single product when signed in', async () => {
    getSession.mockResolvedValue({ data: { session: { access_token: 'jwt-bish1' } } })
    await fetchProduct('p1')
    expect(sentAuthorization()).toBe('Bearer jwt-bish1')
  })

  it('send the session token for the product list when signed in', async () => {
    getSession.mockResolvedValue({ data: { session: { access_token: 'jwt-bish1' } } })
    await fetchProducts(20, 0)
    expect(sentAuthorization()).toBe('Bearer jwt-bish1')
  })

  it('ask for own products with mine=true and the session token', async () => {
    getSession.mockResolvedValue({ data: { session: { access_token: 'jwt-bish1' } } })
    await fetchMyProducts(20, 0)
    expect(stub.mock.calls[0]?.[0]).toBe('http://localhost:8000/api/products?limit=20&offset=0&mine=true')
    expect(sentAuthorization()).toBe('Bearer jwt-bish1')
  })

  it('send no Authorization header when anonymous', async () => {
    getSession.mockResolvedValue({ data: { session: null } })
    await fetchProduct('p1')
    expect(sentAuthorization()).toBeNull()
    stub.mockClear()
    await fetchProducts(20, 0)
    expect(sentAuthorization()).toBeNull()
  })
})
