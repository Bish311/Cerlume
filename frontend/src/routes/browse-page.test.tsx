import { cleanup, fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MAX_IMAGE_BYTES } from '../lib/image-limit'
import { stubObjectUrls } from '../test/object-urls'
import { makeProduct } from '../test/product-fixture'
import { renderApp } from '../test/render-app'

vi.mock('../lib/supabase', async () => {
  const { fakeSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(null) }
})

function stubApi(searchResponse: Response) {
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) =>
      Promise.resolve(url.endsWith('/api/search') ? searchResponse : Response.json({ departments: [] })),
    ),
  )
}

function search(text: string) {
  renderApp('/')
  fireEvent.change(screen.getByLabelText('Search products'), { target: { value: text } })
  fireEvent.click(screen.getByRole('button', { name: 'Search' }))
}

beforeEach(() => {
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('BrowsePage quota', () => {
  it('opens the sign-in prompt when an anonymous search runs out of free searches', async () => {
    const body = { error: 'sign_in_required', message: 'Sign in to continue', trace_id: 't1' }
    stubApi(Response.json(body, { status: 401 }))
    search('grey sofa')
    const dialog = await screen.findByRole('dialog')
    expect(dialog.textContent).toContain("You've used today's free searches. Sign in for more.")
    expect(screen.getByRole('link', { name: 'Sign in' }).getAttribute('href')).toMatch(/^\/login/)
    fireEvent.click(screen.getByRole('button', { name: 'Not now' }))
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('hides the backend error while the sign-in prompt is open', async () => {
    const body = { error: 'sign_in_required', message: 'Sign in to continue', trace_id: 't1' }
    stubApi(Response.json(body, { status: 401 }))
    search('grey sofa')
    await screen.findByRole('dialog')
    expect(screen.queryByRole('alert')).toBeNull()
    expect(screen.queryByText('Sign in to continue')).toBeNull()
  })

  it('shows the waitlist message for a waitlisted user and no prompt', async () => {
    const body = { error: 'waitlisted_quota', message: 'x', trace_id: 't2' }
    stubApi(Response.json(body, { status: 429 }))
    search('grey sofa')
    expect((await screen.findByRole('alert')).textContent).toContain(
      "You're on the waitlist. Free limits reset at midnight UTC.",
    )
    expect(screen.queryByRole('dialog')).toBeNull()
  })
})

describe('BrowsePage restore', () => {
  it('shows the saved results and chips without a new search request', () => {
    const hit = { score: 0.9, product: makeProduct({ title: 'Bish1 restored sofa' }) }
    sessionStorage.setItem(
      'cerlume.browse',
      JSON.stringify({
        v: 3,
        query: { text: 'grey sofa', filters: {}, cleared: [] },
        submitted: { text: 'grey sofa', filters: {}, cleared: [] },
        response: { hits: [hit], parsed: { colour: 'grey' }, relaxed: [], trace_id: 't1' },
      }),
    )
    stubApi(Response.json({ hits: [], parsed: {}, relaxed: [], trace_id: 't2' }))
    renderApp('/')
    expect(screen.getByDisplayValue('grey sofa')).toBeTruthy()
    expect(screen.getByText('Bish1 restored sofa')).toBeTruthy()
    expect(screen.getByRole('group', { name: 'Applied filters' })).toBeTruthy()
    const searched = vi.mocked(fetch).mock.calls.some(([url]) => typeof url === 'string' && url.endsWith('/api/search'))
    expect(searched).toBe(false)
  })
})

describe('BrowsePage image size', () => {
  function chooseImage(size: number) {
    stubObjectUrls()
    stubApi(Response.json({ hits: [], parsed: {}, relaxed: [], trace_id: 't1' }))
    renderApp('/')
    const file = new File(['x'], 'sofa.jpg', { type: 'image/jpeg' })
    Object.defineProperty(file, 'size', { value: size })
    fireEvent.change(screen.getByLabelText('Search with a photo'), { target: { files: [file] } })
  }

  function searchCalls(): number {
    let count = 0
    for (const [url] of vi.mocked(fetch).mock.calls) {
      if (typeof url === 'string' && url.endsWith('/api/search')) {
        count += 1
      }
    }
    return count
  }

  it('blocks an image over 10 MB and sends no search', () => {
    chooseImage(MAX_IMAGE_BYTES + 1)
    expect(screen.getByRole('alert').textContent).toBe('Images must be 10 MB or smaller.')
    expect(searchCalls()).toBe(0)
  })

  it('rejects a dropped text file and keeps the earlier photo', () => {
    chooseImage(5)
    const shown = screen.getByRole('img', { name: 'Your photo' }).getAttribute('src')
    const notes = new File(['bish1'], 'notes.txt', { type: 'text/plain' })
    fireEvent.drop(screen.getByRole('search'), { dataTransfer: { files: [notes] } })
    expect(screen.getByRole('alert').textContent).toBe('Choose a JPEG, PNG or WebP photo.')
    expect(screen.getByRole('img', { name: 'Your photo' }).getAttribute('src')).toBe(shown)
    expect(searchCalls()).toBe(0)
  })

  it('accepts an image of exactly 10 MB and sends no search until Search is pressed', async () => {
    chooseImage(MAX_IMAGE_BYTES)
    expect(screen.queryByRole('alert')).toBeNull()
    expect(searchCalls()).toBe(0)
    const button = screen.getByRole('button', { name: 'Search' })
    expect((button as HTMLButtonElement).disabled).toBe(false)
    fireEvent.click(button)
    await screen.findByText('No products matched your search', { ignore: '[role=status]' })
    expect(searchCalls()).toBe(1)
  })
})
