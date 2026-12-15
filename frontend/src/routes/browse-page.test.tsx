import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { BrowsePage } from './browse-page'

function stubApi(searchResponse: Response) {
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) =>
      Promise.resolve(url.endsWith('/api/search') ? searchResponse : Response.json({ items: [], total: 0 })),
    ),
  )
}

function search(text: string) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter>
        <BrowsePage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  fireEvent.change(screen.getByLabelText('Search furniture'), { target: { value: text } })
  fireEvent.click(screen.getByRole('button', { name: 'Search' }))
}

beforeEach(() => {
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
