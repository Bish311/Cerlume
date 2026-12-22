import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { makeProduct } from '../test/product-fixture'
import { ChatMessage } from './chat-message'

const ID = '6f1d3c1e-0000-4000-8000-000000000001'
const PRODUCT = makeProduct({ id: ID })

beforeEach(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(PRODUCT)))
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

function renderMessage(role: 'user' | 'assistant', content: string) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter>
        <ChatMessage role={role} content={content} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('ChatMessage', () => {
  it('renders a cited product from the api, linked to its page', async () => {
    renderMessage('assistant', `Try [[product:${ID}]] now`)
    const link = await screen.findByRole('link', { name: /Bish1 walnut lamp/ })
    expect(link.getAttribute('href')).toBe(`/p/${ID}`)
    expect(screen.getByText('$45.00')).toBeTruthy()
    expect(screen.getByRole('img', { name: 'Bish1 walnut lamp' })).toBeTruthy()
    expect(screen.getByText(/Try/)).toBeTruthy()
  })

  it('shows markup as plain text, never as html', () => {
    renderMessage('assistant', '<img src=x onerror=alert(1)><b>bold</b>')
    expect(screen.getByText('<img src=x onerror=alert(1)><b>bold</b>')).toBeTruthy()
    expect(document.querySelector('b')).toBeNull()
    expect(document.querySelector('img')).toBeNull()
  })

  it('renders a user message as plain text', () => {
    renderMessage('user', `[[product:${ID}]]`)
    expect(screen.getByText(`[[product:${ID}]]`)).toBeTruthy()
  })

  it('sets a user message on the raised surface', () => {
    renderMessage('user', 'hello')
    expect(screen.getByText('hello').className).toContain('bg-raised')
  })

  it('shows an assistant answer as plain text with no box', () => {
    renderMessage('assistant', 'Sure.')
    const answer = screen.getByText('Sure.').parentElement
    expect(answer?.className).not.toMatch(/\b(bg|border|rounded|p|px|py)\b/)
  })

  it('lets a long word wrap in both kinds of message', () => {
    renderMessage('user', 'mine')
    renderMessage('assistant', 'theirs')
    expect(screen.getByText('mine').className).toContain('wrap-anywhere')
    expect(screen.getByText('theirs').parentElement?.className).toContain('wrap-anywhere')
  })
})
