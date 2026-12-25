import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ADMIN_SESSION, DEMO_SESSION } from '../../test/fake-supabase'
import { makeProduct } from '../../test/product-fixture'
import { sentJson } from '../../test/request'
import { EditPage } from './edit-page'

let session: unknown = ADMIN_SESSION

vi.mock('../../lib/supabase', async () => {
  const { fakeSupabase } = await import('../../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(session) }
})

const PRODUCT = makeProduct({
  title: 'Bish1 walnut chair',
  price_cents: 129900,
  description: 'A low chair.',
  is_mine: false,
})

let stub = vi.fn<typeof fetch>()

function respond(patchBody: string, product = PRODUCT) {
  stub = vi.fn<typeof fetch>((_url, init) =>
    Promise.resolve(init?.method === 'PATCH' ? new Response(patchBody) : Response.json(product)),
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
  session = ADMIN_SESSION
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

function patchBody(): unknown {
  const call = stub.mock.calls.find(([, init]) => init?.method === 'PATCH')
  return sentJson(call?.[1])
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
    expect(screen.queryByRole('list', { name: 'Progress' })).toBeNull()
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

  it('moves focus to the result once the save finishes', async () => {
    respond('event: done\ndata: {"product_id":"p1"}\n\n')
    renderPage()
    fireEvent.change(await screen.findByLabelText('Price (USD)'), { target: { value: '999.00' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }))
    const link = await screen.findByRole('link', { name: 'View product' })
    expect(document.activeElement).toBe(link.parentElement)
  })

  it('shows a notice instead of the form to a non-owner', async () => {
    session = DEMO_SESSION
    respond('')
    renderPage()
    const notice = await screen.findByRole('alert')
    expect(notice.textContent).toBe('You can only edit your own products.')
    expect(notice.classList.contains('font-bold')).toBe(true)
    expect(notice.classList.contains('text-center')).toBe(false)
    expect(screen.queryByRole('button', { name: 'Save changes' })).toBeNull()
  })

  it('lets a demo user edit their own product and clear its brand', async () => {
    session = DEMO_SESSION
    respond('event: done\ndata: {"product_id":"p1"}\n\n', { ...PRODUCT, is_mine: true, brand: 'Bish1 Works' })
    renderPage()
    fireEvent.change(await screen.findByLabelText(/^Brand/), { target: { value: '' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }))
    expect(await screen.findByRole('link', { name: 'View product' })).toBeTruthy()
    expect(patchBody()).toEqual({ brand: '' })
    expect(screen.getByLabelText('Price (USD)').getAttribute('inputmode')).toBe('decimal')
  })

  it('reads the product with the session token so private ones load', async () => {
    respond('')
    renderPage()
    await screen.findByRole('button', { name: 'Save changes' })
    const headers = new Headers(stub.mock.calls[0]?.[1]?.headers)
    expect(headers.get('Authorization')).toBe('Bearer jwt-admin')
  })

  it('wraps a long title in the heading and in a failed save', async () => {
    const failure = { error: 'conflict', message: 'Bish1walnutchair is locked', trace_id: 't1' }
    vi.stubGlobal(
      'fetch',
      vi.fn<typeof fetch>((_url, init) =>
        Promise.resolve(
          init?.method === 'PATCH' ? Response.json(failure, { status: 409 }) : Response.json(PRODUCT),
        ),
      ),
    )
    renderPage()
    fireEvent.change(await screen.findByLabelText('Price (USD)'), { target: { value: '999.00' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }))
    expect((await screen.findByRole('alert')).classList.contains('wrap-anywhere')).toBe(true)
    expect(screen.getByRole('heading', { level: 1 }).classList.contains('wrap-anywhere')).toBe(true)
  })

  it('does not call the server when nothing changed', async () => {
    respond('')
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: 'Save changes' }))
    expect(screen.getByRole('alert').textContent).toMatch(/nothing/i)
    expect(stub).toHaveBeenCalledTimes(1)
  })
})
