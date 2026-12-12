import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { patchProduct, uploadProduct, useDeleteProduct } from './dashboard'

const getSession = vi.fn()

vi.mock('../lib/supabase', () => ({ getSupabase: () => ({ auth: { getSession } }) }))

function stubFetch(response: Response): ReturnType<typeof vi.fn> {
  const stub = vi.fn().mockResolvedValue(response)
  vi.stubGlobal('fetch', stub)
  return stub
}

beforeEach(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  getSession.mockResolvedValue({ data: { session: { access_token: 'jwt-bish1' } } })
})

afterEach(() => {
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

describe('uploadProduct', () => {
  it('posts the form with the bearer token and streams events', async () => {
    const stub = stubFetch(new Response('event: done\ndata: {"product_id":"p1"}\n\n'))
    const form = new FormData()
    form.set('title', 'Bish1 chair')
    const events: string[] = []
    await uploadProduct(form, 'jwt-bish1', (event) => {
      events.push(event)
    })
    expect(events).toEqual(['done'])
    const [url, init] = stub.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('http://localhost:8000/api/products')
    expect(init.method).toBe('POST')
    expect(init.body).toBe(form)
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer jwt-bish1')
  })
})

describe('patchProduct', () => {
  it('patches json to the product url', async () => {
    const stub = stubFetch(new Response('event: done\ndata: {"product_id":"p1"}\n\n'))
    await patchProduct('p1', { price_cents: 500 }, 'jwt-bish1', () => undefined)
    const [url, init] = stub.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('http://localhost:8000/api/products/p1')
    expect(init.method).toBe('PATCH')
    expect(init.body).toBe('{"price_cents":500}')
    expect(new Headers(init.headers).get('Content-Type')).toBe('application/json')
  })
})

describe('useDeleteProduct', () => {
  it('deletes with the session token and invalidates the product lists', async () => {
    const stub = stubFetch(new Response(null, { status: 204 }))
    const client = new QueryClient()
    const invalidate = vi.spyOn(client, 'invalidateQueries')
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>
        <MemoryRouter>{children}</MemoryRouter>
      </QueryClientProvider>
    )
    const { result } = renderHook(() => useDeleteProduct(), { wrapper })
    result.current.mutate('p1')
    await waitFor(() => {
      expect(invalidate).toHaveBeenCalledWith({ queryKey: ['products'] })
    })
    const [url, init] = stub.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('http://localhost:8000/api/products/p1')
    expect(init.method).toBe('DELETE')
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer jwt-bish1')
  })
})
