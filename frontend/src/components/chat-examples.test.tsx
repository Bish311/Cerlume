import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { chatBodies, renderPage, send, stubChat, turn } from '../test/chat-fixtures'
import { ChatExamples } from './chat-examples'

const EXAMPLES = ['A wooden desk lamp under $50', 'Compare two office chairs', 'Running shoes for daily training']

function exampleButtons() {
  return EXAMPLES.map((name) => screen.queryByRole('button', { name }))
}

beforeEach(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('ChatExamples', () => {
  it('hands the picked text to its owner', () => {
    const onPick = vi.fn()
    render(<ChatExamples onPick={onPick} />)
    for (const name of EXAMPLES) {
      fireEvent.click(screen.getByRole('button', { name }))
    }
    expect(onPick.mock.calls).toEqual(EXAMPLES.map((name) => [name]))
  })

  it.each(EXAMPLES)('fills the box with "%s", focuses it and sends nothing', (name) => {
    const fetch = vi.fn()
    vi.stubGlobal('fetch', fetch)
    const scroll = vi.spyOn(Element.prototype, 'scrollIntoView')
    renderPage()
    fireEvent.click(screen.getByRole('button', { name }))
    const box = screen.getByLabelText<HTMLInputElement>('Message')
    expect(box.value).toBe(name)
    expect(document.activeElement).toBe(box)
    expect(fetch).not.toHaveBeenCalled()
    expect(scroll).not.toHaveBeenCalled()
  })

  it('sends a picked example once when the reader submits it', async () => {
    stubChat(() => new Response(turn('Sure.')))
    renderPage()
    fireEvent.click(screen.getByRole('button', { name: 'Compare two office chairs' }))
    fireEvent.click(screen.getByRole('button', { name: 'Send' }))
    await screen.findByText('Sure.')
    expect(chatBodies).toEqual([{ message: 'Compare two office chairs', history: [] }])
  })

  it('goes away while the first message is pending', async () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(() => undefined)))
    renderPage()
    expect(exampleButtons()).not.toContain(null)
    send('hello')
    await screen.findByText('Thinking...')
    expect(exampleButtons()).toEqual([null, null, null])
  })

  it('stays away after an answer', async () => {
    stubChat(() => new Response(turn('Sure.')))
    renderPage()
    send('hello')
    await screen.findByText('Sure.')
    expect(exampleButtons()).toEqual([null, null, null])
  })

  it('comes back when a quota stop empties the chat', async () => {
    const body = { error: 'daily_quota', message: 'x', trace_id: 't9' }
    stubChat(() => Response.json(body, { status: 429 }))
    renderPage()
    send('hello')
    await screen.findByRole('alert')
    expect(exampleButtons()).not.toContain(null)
  })
})
