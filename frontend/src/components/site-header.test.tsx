import { cleanup, fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { IMAGE_TOO_LARGE, MAX_IMAGE_BYTES } from '../lib/image-limit'
import { DEMO_SESSION } from '../test/fake-supabase'
import { stubObjectUrls } from '../test/object-urls'
import {
  TITLE,
  SIGN_IN_REQUIRED,
  router,
  start,
  searchBox,
  submit,
  searched,
  searchCount,
  follow,
  go,
  expectCleared,
  expectKept,
} from '../test/search-app'

vi.mock('../lib/supabase', async () => {
  const { liveSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => liveSupabase.current, sendCode: vi.fn(), verifyCode: vi.fn() }
})

beforeEach(() => {
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

const CHAT_HEADING = 'Ask about the catalogue'

function choosePhoto(size = 5) {
  stubObjectUrls()
  const file = new File(['x'], 'sofa.jpg', { type: 'image/jpeg' })
  Object.defineProperty(file, 'size', { value: size })
  fireEvent.change(screen.getByLabelText('Search with a photo'), { target: { files: [file] } })
}

function current(name: string): string | null {
  return screen.getByRole('link', { name }).getAttribute('aria-current')
}

describe('SiteHeader', () => {
  it('starts the page with a skip link to the content', () => {
    start(null)
    const first = screen.getAllByRole('link')[0]
    expect(first?.textContent).toBe('Skip to content')
    expect(first?.getAttribute('href')).toBe('#content')
    expect(screen.getByRole('main').id).toBe('content')
    expect(screen.getByRole('main').getAttribute('tabindex')).toBe('-1')
  })

  it('marks the page you are on', async () => {
    start(DEMO_SESSION)
    expect(screen.getByRole('link', { name: 'Account' }).getAttribute('href')).toBe('/dashboard')
    expect(current('Chat')).toBeNull()
    expect(current('Account')).toBeNull()
    follow('Chat')
    expect(current('Chat')).toBe('page')
    await go('/dashboard')
    expect(current('Account')).toBe('page')
    expect(current('Chat')).toBeNull()
    await go('/dashboard/upload')
    expect(current('Account')).toBe('page')
  })

  it('goes home from another page and searches once', async () => {
    start(null)
    follow('Chat')
    submit('grey sofa')
    await screen.findByText(TITLE)
    expect(router.state.location.pathname).toBe('/')
    expect(screen.queryByRole('heading', { name: CHAT_HEADING })).toBeNull()
    expect(searchCount()).toBe(1)
  })

  it('adds no history entry when already home', async () => {
    await searched(null)
    expect(router.state.historyAction).toBe('POP')
    expect(searchCount()).toBe(1)
  })

  it('sends nothing and stays put on an empty submit', async () => {
    start(null)
    follow('Chat')
    submit('   ')
    await new Promise((settled) => setTimeout(settled, 20))
    expect(router.state.location.pathname).toBe('/chat')
    expect(searchCount()).toBe(0)
  })

  it('searches by photo alone from another page', async () => {
    start(null)
    follow('Chat')
    choosePhoto()
    expect(searchCount()).toBe(0)
    expect(router.state.location.pathname).toBe('/chat')
    fireEvent.click(screen.getByRole('button', { name: 'Search' }))
    await screen.findByText(TITLE)
    expect(router.state.location.pathname).toBe('/')
    expect(searchCount()).toBe(1)
    expect(screen.getByRole('img', { name: 'Your photo' })).toBeTruthy()
  })

  it('opens the sign-in prompt at home for a rejected search from chat', async () => {
    start(null, () => Promise.resolve(Response.json(SIGN_IN_REQUIRED, { status: 401 })))
    follow('Chat')
    submit('grey sofa')
    expect(await screen.findByRole('dialog')).toBeTruthy()
    expect(router.state.location.pathname).toBe('/')
    await waitFor(() => {
      expect(searchCount()).toBe(1)
    })
  })

  it('clears the search and opens home from the logo', async () => {
    await searched(null)
    follow('Chat')
    follow('Cerlume')
    expect(router.state.location.pathname).toBe('/')
    expectCleared()
  })

  it.each([{ ctrlKey: true }, { metaKey: true }, { shiftKey: true }, { altKey: true }, { button: 1 }])('keeps the search when the logo is opened elsewhere with %o', async (click) => {
    await searched(null)
    const stay = (event: Event) => { event.preventDefault() }
    document.addEventListener('click', stay)
    fireEvent.click(screen.getByRole('link', { name: 'Cerlume' }), click)
    document.removeEventListener('click', stay)
    expectKept()
  })

  it('reports an oversized photo under the bar on any page', () => {
    start(null)
    follow('Chat')
    choosePhoto(MAX_IMAGE_BYTES + 1)
    expect(screen.getByRole('alert').textContent).toBe(IMAGE_TOO_LARGE)
    expect(screen.queryByRole('img', { name: 'Your photo' })).toBeNull()
    expect(searchBox().value).toBe('')
    expect(searchCount()).toBe(0)
  })
})
