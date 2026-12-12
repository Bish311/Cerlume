import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Product } from '../../api/types'
import { ADMIN_SESSION } from '../../test/fake-supabase'
import { EditPage } from './edit-page'

vi.mock('../../lib/supabase', async () => {
  const { fakeSupabase } = await import('../../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(ADMIN_SESSION) }
})

const PRODUCT = {
  id: 'p1',
  title: 'Bish1 walnut chair',
  brand: null,
  price_cents: 129900,
  inventory_count: 3,
  details: null,
  description: 'A low chair.',
} as Product

let stub = vi.fn()

function respond(patchBody: string) {
  stub = vi.fn((_url: string, init?: RequestInit) =>
    Promise.resolve(init?.method === 'PATCH' ? new Response(patchBody) : Response.json(PRODUCT)),
  )
  vi.stubGlobal('fetch', stub)
}

function renderPage() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={['/dashboard/edit/p1']}>
        <Routes>
          <Route path="/dashboard/edit/:id" element={<EditPage />} />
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

function patchBody(): unknown {
  const call = stub.mock.calls.find(([, init]) => (init as RequestInit | undefined)?.method === 'PATCH')
  return JSON.parse((call?.[1] as RequestInit).body as string)
}

describe('EditPage', () => {
  it('sends only the price and finishes at once for a price-only edit', async () => {
    respond('event: done\ndata: {"product_id":"p1"}\n\n')
    renderPage()
    fireEvent.change(await screen.findByLabelText('Price (USD)'), { target: { value: '999.00' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }))
    expect((await screen.findByRole('link', { name: 'View product' })).getAttribute('href')).toBe('/p/p1')
    expect(patchBody()).toEqual({ price_cents: 99900 })
    expect(screen.queryByText(/: running$/)).toBeNull()
  })

  it('shows the steps of a title edit', async () => {
    const step = { step: 'embed', status: 'done', detail: '' }
    respond(`event: step\ndata: ${JSON.stringify(step)}\n\nevent: done\ndata: {"product_id":"p1"}\n\n`)
    renderPage()
    fireEvent.change(await screen.findByLabelText('Title'), { target: { value: 'Bish1 oak chair' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }))
    expect(await screen.findByText('Embed: done')).toBeTruthy()
    expect(patchBody()).toEqual({ title: 'Bish1 oak chair' })
  })

  it('does not call the server when nothing changed', async () => {
    respond('')
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: 'Save changes' }))
    expect(screen.getByRole('alert').textContent).toMatch(/nothing/i)
    expect(stub).toHaveBeenCalledTimes(1)
  })
})
