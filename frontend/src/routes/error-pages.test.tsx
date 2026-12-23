import { cleanup, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { stubApi } from '../test/catalogue-api'
import { renderApp } from '../test/render-app'

vi.mock('../lib/supabase', async () => {
  const { fakeSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(null) }
})

vi.mock('./chat-page', () => ({
  ChatPage: () => {
    throw new Error('Bish1 secret detail')
  },
}))

beforeEach(() => {
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  stubApi()
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('unknown address', () => {
  it.each(['/nowhere', '/dashboard/nowhere'])('says %s was not found, with a way home', (path) => {
    renderApp(path)
    expect(screen.getByRole('heading', { level: 1, name: 'Page not found' })).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Back to home' }).getAttribute('href')).toBe('/')
    expect(screen.getByRole('banner')).toBeTruthy()
  })
})

describe('a crash while rendering', () => {
  it('says so plainly and offers a link that reloads home, without the error text', () => {
    vi.spyOn(console, 'error').mockImplementation(() => undefined)
    vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    renderApp('/chat')
    expect(screen.getByText('Something went wrong.')).toBeTruthy()
    const home = screen.getByRole('link', { name: 'Back to home' })
    expect(home.getAttribute('href')).toBe('/')
    expect(home.hasAttribute('data-discover')).toBe(false)
    expect(document.body.textContent).not.toContain('secret detail')
    expect(document.body.textContent).not.toContain('at ChatPage')
    expect(document.title).toBe('Something went wrong - Cerlume')
  })
})
