import { cleanup, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { renderPage, send, stubChat } from '../test/chat-fixtures'

beforeEach(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('ChatPage stream handling', () => {
  it('aborts the stream when the page unmounts', async () => {
    let signal: AbortSignal | null | undefined
    vi.stubGlobal(
      'fetch',
      vi.fn((_url: string, init?: RequestInit) => {
        signal = init?.signal
        return new Promise<Response>(() => undefined)
      }),
    )
    const view = renderPage()
    send('hello')
    await vi.waitFor(() => {
      expect(signal?.aborted).toBe(false)
    })
    view.unmount()
    expect(signal?.aborted).toBe(true)
  })

  it('shows no error for an aborted request', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new DOMException('aborted', 'AbortError')))
    renderPage()
    send('hello')
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: 'Send' }).hasAttribute('disabled')).toBe(false)
    })
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('shows an error when the stream ends without an answer', async () => {
    stubChat(() => new Response('event: done\ndata: {}\n\n'))
    renderPage()
    send('hello')
    expect((await screen.findByRole('alert')).textContent).toMatch(/closed before/i)
  })
})
