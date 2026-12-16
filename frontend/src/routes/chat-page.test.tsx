import { cleanup, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ID, chatBodies, renderPage, send, stubChat, turn } from '../test/chat-fixtures'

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
    expect(chatBodies.at(-1)).toHaveProperty('history.length', 20)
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

  it('shows the waitlist message when a waitlisted user runs out of chats', async () => {
    const body = { error: 'waitlisted_quota', message: 'x', trace_id: 't3' }
    stubChat(() => Response.json(body, { status: 429 }))
    renderPage()
    send('hello')
    expect((await screen.findByRole('alert')).textContent).toBe(
      "You're on the waitlist. Free limits reset at midnight UTC.",
    )
  })

  it('shows the daily limit message for a demo user', async () => {
    const body = { error: 'daily_quota', message: 'x', trace_id: 't4' }
    stubChat(() => Response.json(body, { status: 429 }))
    renderPage()
    send('hello')
    expect((await screen.findByRole('alert')).textContent).toBe(
      "You've reached today's limit. It resets at midnight UTC.",
    )
  })

  it('opens the sign-in prompt when an anonymous visitor runs out of chats', async () => {
    const body = { error: 'sign_in_required', message: 'Sign in', trace_id: 't5' }
    stubChat(() => Response.json(body, { status: 401 }))
    renderPage()
    send('hello')
    expect((await screen.findByRole('dialog')).textContent).toContain('Sign in for more.')
    expect(screen.getByRole('link', { name: 'Sign in' }).getAttribute('href')).toMatch(/^\/login/)
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it.each([
    ['sign_in_required', 401],
    ['waitlisted_quota', 429],
    ['daily_quota', 429],
  ])('removes the unanswered message after a %s stop', async (code, status) => {
    const body = { error: code, message: 'x', trace_id: 't6' }
    stubChat(() => Response.json(body, { status }))
    renderPage()
    send('hello there')
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: 'Send' }).hasAttribute('disabled')).toBe(false)
    })
    expect(screen.queryByText('hello there')).toBeNull()
  })

  it('removes the unanswered message when the stream stops on a quota error', async () => {
    const error = { error: 'daily_quota', message: 'x', trace_id: 't7' }
    stubChat(() => new Response(`event: error\ndata: ${JSON.stringify(error)}\n\n`))
    renderPage()
    send('hello there')
    await screen.findByRole('alert')
    expect(screen.queryByText('hello there')).toBeNull()
  })

  it('keeps the message when the stop is not a quota stop', async () => {
    const body = { error: 'rate_limited', message: 'slow down', trace_id: 't8' }
    stubChat(() => Response.json(body, { status: 429 }))
    renderPage()
    send('hello there')
    await screen.findByRole('alert')
    expect(screen.getByText('hello there')).toBeTruthy()
  })

  it('has a polite log and one persistent status element', async () => {
    stubChat(() => new Response(turn('Sure.')))
    renderPage()
    expect(screen.getByRole('log').getAttribute('aria-live')).toBe('polite')
    const status = screen.getByRole('status')
    expect(status.textContent).toBe('')
    send('hello')
    await screen.findAllByText('Sure.')
    expect(screen.getByRole('status')).toBe(status)
  })

  it('shows an error event from the stream', async () => {
    const error = { error: 'internal_error', message: 'internal error', trace_id: 't2' }
    stubChat(() => new Response(`event: error\ndata: ${JSON.stringify(error)}\n\n`))
    renderPage()
    send('hello')
    expect((await screen.findByRole('alert')).textContent).toBe('internal error')
  })
})
