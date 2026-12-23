import { cleanup, fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ADMIN_SESSION } from '../test/fake-supabase'
import { makeProduct } from '../test/product-fixture'
import { renderApp } from '../test/render-app'
import { reply, start, submit } from '../test/search-app'

vi.mock('../lib/supabase', async () => {
  const { liveSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => liveSupabase.current, sendCode: vi.fn(), verifyCode: vi.fn() }
})

const DOWN = { error: 'server_error', message: 'Catalogue is down', trace_id: 'trace-bish1' }
const ITEM = makeProduct({ title: 'Bish1 walnut lamp' })
const SHELF = { slug: 'shoes', name: 'Shoes', cover: ITEM, items: [ITEM] }

beforeEach(async () => {
  const { fakeSupabase, liveSupabase } = await import('../test/fake-supabase')
  liveSupabase.current = fakeSupabase(null)
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

function good(url: URL): Response {
  if (url.pathname === '/api/departments') return Response.json({ departments: [SHELF] })
  if (url.pathname === '/api/products') return Response.json({ items: [ITEM], total: 1 })
  return Response.json(ITEM)
}

function failOnce(path: string) {
  let failed = false
  vi.stubGlobal(
    'fetch',
    vi.fn((input: string) => {
      const url = new URL(input)
      if (url.pathname === path && !failed) {
        failed = true
        return Promise.resolve(Response.json(DOWN, { status: 500 }))
      }
      return Promise.resolve(good(url))
    }),
  )
}

function retryButton() {
  return screen.queryByRole('button', { name: 'Try again' })
}

describe('a failed load on a browsing page', () => {
  it.each([
    ['/', '/api/departments'],
    ['/d/shoes', '/api/departments'],
    ['/d/shoes', '/api/products'],
    ['/all', '/api/products'],
    ['/p/p1', '/api/products/p1'],
  ])('can be retried on %s when %s fails', async (page, path) => {
    failOnce(path)
    renderApp(page)
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('Catalogue is down')
    expect(alert.textContent).toContain('trace-bish1')
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect((await screen.findAllByText('Bish1 walnut lamp')).length).toBeGreaterThan(0)
    expect(screen.queryByRole('alert')).toBeNull()
  })
})

describe('focus after Try again', () => {
  it('moves to the content without scrolling, as the button goes away', async () => {
    failOnce('/api/products')
    renderApp('/all')
    const button = await screen.findByRole('button', { name: 'Try again' })
    const focus = vi.spyOn(screen.getByRole('main'), 'focus')
    button.focus()
    fireEvent.click(button)
    await screen.findByText('Bish1 walnut lamp')
    expect(document.activeElement).toBe(screen.getByRole('main'))
    expect(focus).toHaveBeenCalledWith({ preventScroll: true })
  })
})

describe('a failed load elsewhere', () => {
  it('offers no retry for a search', async () => {
    start(null, reply(DOWN, 500))
    submit('grey sofa')
    await screen.findByRole('alert')
    expect(retryButton()).toBeNull()
  })

  it.each(['/dashboard', '/dashboard/edit/p1', '/dashboard/waitlist', '/dashboard/analytics'])(
    'offers no retry on %s',
    async (page) => {
      const { fakeSupabase, liveSupabase } = await import('../test/fake-supabase')
      liveSupabase.current = fakeSupabase(ADMIN_SESSION)
      vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(Response.json(DOWN, { status: 500 }))))
      renderApp(page)
      await screen.findByRole('alert')
      expect(retryButton()).toBeNull()
    },
  )
})
