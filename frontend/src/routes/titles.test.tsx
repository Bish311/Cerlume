import { cleanup, fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { stubApi } from '../test/catalogue-api'
import { ADMIN_SESSION } from '../test/fake-supabase'
import { stubObjectUrls } from '../test/object-urls'
import { makeProduct } from '../test/product-fixture'
import { renderApp } from '../test/render-app'
import { FOUND, TITLE, go, start, submit } from '../test/search-app'

vi.mock('../lib/supabase', async () => {
  const { liveSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => liveSupabase.current, sendCode: vi.fn(), verifyCode: vi.fn() }
})

beforeEach(async () => {
  const { fakeSupabase, liveSupabase } = await import('../test/fake-supabase')
  liveSupabase.current = fakeSupabase(null)
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  stubApi()
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

async function titled(title: string) {
  await waitFor(() => {
    expect(document.title).toBe(title)
  })
}

async function signInAsAdmin() {
  const { fakeSupabase, liveSupabase } = await import('../test/fake-supabase')
  liveSupabase.current = fakeSupabase(ADMIN_SESSION)
}

describe('page titles', () => {
  it.each([
    ['/', 'Cerlume'],
    ['/d/shoes', 'Shoes - Cerlume'],
    ['/d/unknown', 'Department not found - Cerlume'],
    ['/all', 'All products - Cerlume'],
    ['/chat', 'Chat - Cerlume'],
    ['/login', 'Sign in - Cerlume'],
    ['/nowhere', 'Page not found - Cerlume'],
  ])('titles %s', async (path, title) => {
    renderApp(path)
    await titled(title)
  })

  it.each([
    ['/dashboard', 'Products - Cerlume'],
    ['/dashboard/upload', 'Upload - Cerlume'],
    ['/dashboard/edit/p1', 'Edit product - Cerlume'],
    ['/dashboard/waitlist', 'Waitlist - Cerlume'],
    ['/dashboard/analytics', 'Analytics - Cerlume'],
  ])('titles %s even when its data fails', async (path, title) => {
    await signInAsAdmin()
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(Response.json({}, { status: 500 }))))
    renderApp(path)
    await titled(title)
  })

  it('titles a product page by its product, and sensibly while it loads or fails', async () => {
    let answer: (response: Response) => void = () => undefined
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>((done) => (answer = done))))
    renderApp('/p/p1')
    await titled('Product - Cerlume')
    await waitFor(() => {
      expect(fetch).toHaveBeenCalled()
    })
    answer(Response.json(makeProduct({ title: 'Bish1 walnut lamp' })))
    await titled('Bish1 walnut lamp - Cerlume')
  })

  it('keeps a title while a department loads', () => {
    stubApi(() => new Promise<Response>(() => undefined))
    renderApp('/d/shoes')
    expect(document.title).toBe('Cerlume')
  })

  it('titles search results by the searched words, not the words being typed', async () => {
    start(null)
    submit('grey sofa')
    await screen.findByText(TITLE)
    await titled('grey sofa - Cerlume')
    await go('/chat')
    await titled('Chat - Cerlume')
  })

  it('titles a search by photo alone', async () => {
    stubObjectUrls()
    start(null, () => Promise.resolve(Response.json(FOUND)))
    const file = new File(['x'], 'sofa.jpg', { type: 'image/jpeg' })
    fireEvent.change(screen.getByLabelText('Search with a photo'), { target: { files: [file] } })
    submit('')
    await screen.findByText(TITLE)
    await titled('Photo search - Cerlume')
  })
})
