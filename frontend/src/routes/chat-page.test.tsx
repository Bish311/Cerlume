import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ChatPage } from './chat-page'

const ID = '6f1d3c1e-0000-4000-8000-000000000001'
const PRODUCT = { id: ID, title: 'Bish1 walnut lamp', price_cents: 4500, image_url: 'http://x/l.jpg' }
const STATUS = { tool: 'search_products', query: 'lamps', price_max_cents: 5000, result_count: 8 }

function turn(text: string): string {
  const answer = { text, product_ids: [ID] }
  return [
    `event: status\ndata: ${JSON.stringify(STATUS)}\n\n`,
    `event: answer\ndata: ${JSON.stringify(answer)}\n\n`,
    'event: done\ndata: {}\n\n',
  ].join('')
}

let chatBodies: unknown[] = []

function stubChat(respond: () => Response) {
  chatBodies = []
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith('/api/chat')) {
        chatBodies.push(JSON.parse(init?.body as string))
        return Promise.resolve(respond())
      }
      return Promise.resolve(Response.json(PRODUCT))
    }),
  )
}

function renderPage() {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter>
        <ChatPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

function send(text: string) {
  fireEvent.change(screen.getByLabelText('Message'), { target: { value: text } })
  fireEvent.click(screen.getByRole('button', { name: 'Send' }))
}

beforeEach(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('ChatPage', () => {
  it('shows the tool step, the whole answer and the product card', async () => {
    stubChat(() => new Response(turn(`Try [[product:${ID}]] for lamps`)))
    renderPage()
    send('cheap lamps')
    expect(await screen.findByText('Searching lamps under $50.00… 8 found')).toBeTruthy()
    expect(await screen.findByRole('link', { name: /Bish1 walnut lamp/ })).toBeTruthy()
    expect(screen.getByText('cheap lamps')).toBeTruthy()
    expect(chatBodies[0]).toEqual({ message: 'cheap lamps', history: [] })
  })

  it('sends earlier turns as history and keeps only the last 20', async () => {
    stubChat(() => new Response(turn('Sure.')))
    renderPage()
    for (let index = 0; index < 12; index += 1) {
      send(`question ${String(index)}`)
      await screen.findAllByText('Sure.')
      await vi.waitFor(() => {
        expect(screen.getByRole('button', { name: 'Send' }).hasAttribute('disabled')).toBe(false)
      })
    }
    const last = chatBodies.at(-1) as { history: unknown[] }
    expect(last.history).toHaveLength(20)
    expect(chatBodies[1]).toEqual({
      message: 'question 1',
      history: [
        { role: 'user', content: 'question 0' },
        { role: 'assistant', content: 'Sure.' },
      ],
    })
  })

  it('shows a friendly message when the rate limit is hit', async () => {
    const body = { error: 'rate_limited', message: 'slow down', trace_id: 't1' }
    stubChat(() => Response.json(body, { status: 429 }))
    renderPage()
    send('hello')
    expect((await screen.findByRole('alert')).textContent).toMatch(/too many messages/i)
  })

  it('shows an error event from the stream', async () => {
    const error = { error: 'internal_error', message: 'internal error', trace_id: 't2' }
    stubChat(() => new Response(`event: error\ndata: ${JSON.stringify(error)}\n\n`))
    renderPage()
    send('hello')
    expect((await screen.findByRole('alert')).textContent).toBe('internal error')
  })
})
