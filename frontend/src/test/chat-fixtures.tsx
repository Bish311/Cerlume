import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { vi } from 'vitest'
import { MemoryRouter } from 'react-router'
import { ChatPage } from '../routes/chat-page'
import { makeProduct } from './product-fixture'
import { sentJson } from './request'

Element.prototype.scrollIntoView = () => undefined

export const ID = '6f1d3c1e-0000-4000-8000-000000000001'
const PRODUCT = makeProduct({ id: ID, image_url: 'http://x/l.jpg' })
const STATUS = { tool: 'search_products', query: 'lamps', price_max_cents: 5000, result_count: 8 }

export function turn(text: string): string {
  const answer = { text }
  return [
    `event: status\ndata: ${JSON.stringify(STATUS)}\n\n`,
    `event: answer\ndata: ${JSON.stringify(answer)}\n\n`,
    'event: done\ndata: {}\n\n',
  ].join('')
}

export const chatBodies: unknown[] = []

export function stubChat(respond: () => Response) {
  chatBodies.length = 0
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith('/api/chat')) {
        chatBodies.push(sentJson(init))
        return Promise.resolve(respond())
      }
      return Promise.resolve(Response.json(PRODUCT))
    }),
  )
}

export function renderPage() {
  return render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter>
        <ChatPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

export function send(text: string) {
  fireEvent.change(screen.getByLabelText('Message'), { target: { value: text } })
  fireEvent.click(screen.getByRole('button', { name: 'Send' }))
}
