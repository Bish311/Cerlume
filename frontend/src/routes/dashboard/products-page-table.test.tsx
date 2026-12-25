import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ADMIN_SESSION } from '../../test/fake-supabase'
import { makeProduct } from '../../test/product-fixture'
import { ProductsPage } from './products-page'

vi.mock('../../lib/supabase', async () => {
  const { fakeSupabase } = await import('../../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(ADMIN_SESSION) }
})

Element.prototype.scrollIntoView = () => undefined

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

let stub = vi.fn<typeof fetch>()

function deletes(): number {
  let count = 0
  for (const [, init] of stub.mock.calls) {
    if (init?.method === 'DELETE') {
      count += 1
    }
  }
  return count
}

async function askToDelete(): Promise<HTMLElement> {
  renderPage()
  fireEvent.click(await screen.findByRole('button', { name: 'Delete Bish1 own chair' }))
  return screen.getByRole('button', { name: 'Confirm delete' })
}

beforeEach(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  const items = [makeProduct({ title: 'Bish1 own chair', visibility: 'private' })]
  const failure = { error: 'conflict', message: 'Bish1 own chair is locked', trace_id: 't1' }
  stub = vi.fn<typeof fetch>((_url, init) =>
    Promise.resolve(
      init?.method === 'DELETE' ? Response.json(failure, { status: 409 }) : Response.json({ items, total: 40 }),
    ),
  )
  vi.stubGlobal('fetch', stub)
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('ProductsPage table', () => {
  it('puts the table in a named region and right-aligns the number columns', async () => {
    renderPage()
    const region = await screen.findByRole('region', { name: 'Your products' })
    expect(within(region).getByRole('table')).toBeTruthy()
    for (const name of ['Price', 'Stock']) {
      expect(screen.getByRole('columnheader', { name }).className).toContain('text-right')
    }
  })

  it('keeps the confirm button in view after it replaces Delete', async () => {
    const scroll = vi.spyOn(Element.prototype, 'scrollIntoView')
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: 'Delete Bish1 own chair' }))
    expect(scroll.mock.contexts).toEqual([screen.getByRole('button', { name: 'Confirm delete' })])
    scroll.mockRestore()
  })

  it('has one level 1 heading', async () => {
    renderPage()
    await screen.findByRole('link', { name: 'Bish1 own chair' })
    const headings = screen.getAllByRole('heading', { level: 1 })
    expect(headings.map((heading) => heading.textContent)).toEqual(['Products'])
  })

  it('caps the title narrowly on phones so that Edit shows', async () => {
    renderPage()
    const title = await screen.findByRole('link', { name: 'Bish1 own chair' })
    expect(title.parentElement?.classList.contains('max-w-26')).toBe(true)
    expect(screen.getByText('Private').classList.contains('whitespace-nowrap')).toBe(true)
  })

  it('ignores the second click of a double click on the confirm button', async () => {
    const confirm = await askToDelete()
    fireEvent.click(confirm, { detail: 2 })
    fireEvent.click(confirm, { detail: 3 })
    expect(screen.getByRole('button', { name: 'Confirm delete' })).toBeTruthy()
    expect(deletes()).toBe(0)
    fireEvent.click(confirm, { detail: 1 })
    await vi.waitFor(() => {
      expect(deletes()).toBe(1)
    })
    expect((await screen.findByRole('alert')).classList.contains('wrap-anywhere')).toBe(true)
  })

  it('blocks a held Enter on the confirm button, but not a press or a held Tab', async () => {
    const confirm = await askToDelete()
    expect(fireEvent.keyDown(confirm, { key: 'Enter', repeat: true })).toBe(false)
    expect(fireEvent.keyDown(confirm, { key: 'Enter' })).toBe(true)
    expect(fireEvent.keyDown(confirm, { key: 'Tab', repeat: true })).toBe(true)
  })

  it('drops an open confirmation when the page of products changes', async () => {
    await askToDelete()
    fireEvent.click(screen.getByRole('button', { name: 'Next' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Previous' }))
    expect(await screen.findByRole('button', { name: 'Delete Bish1 own chair' })).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Confirm delete' })).toBeNull()
  })
})
