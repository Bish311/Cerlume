import { cleanup, fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { renderPage, send, stubChat, turn } from '../test/chat-fixtures'

beforeEach(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('ChatPage scrolling on send', () => {
  it('brings the end of the chat into view once for each send, never for a reply', async () => {
    const shown: boolean[] = []
    const scroll = vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(() => {
      shown.push(screen.queryByText('cheap lamps') !== null)
    })
    stubChat(() => new Response(turn('Sure.')))
    renderPage()
    expect(scroll).not.toHaveBeenCalled()
    send('cheap lamps')
    await screen.findByText('Sure.')
    expect(shown).toEqual([true])
    expect(scroll).toHaveBeenCalledWith({ block: 'end' })
    send('dear lamps')
    await vi.waitFor(() => {
      expect(screen.getAllByText('Sure.')).toHaveLength(2)
    })
    expect(scroll).toHaveBeenCalledTimes(2)
  })

  it('does not scroll again when a rejected message is taken back', async () => {
    const scroll = vi.spyOn(Element.prototype, 'scrollIntoView')
    let reply: (response: Response) => void = () => undefined
    const held = new Promise<Response>((resolve) => {
      reply = resolve
    })
    vi.stubGlobal('fetch', vi.fn(() => held))
    renderPage()
    send('hello there')
    await vi.waitFor(() => {
      expect(scroll).toHaveBeenCalledTimes(1)
    })
    reply(Response.json({ error: 'daily_quota', message: 'x', trace_id: 't9' }, { status: 429 }))
    await screen.findByRole('alert')
    expect(screen.queryByText('hello there')).toBeNull()
    expect(scroll).toHaveBeenCalledTimes(1)
  })

  it('leaves focus in the message box after the Send button', () => {
    stubChat(() => new Response(turn('Sure.')))
    renderPage()
    screen.getByRole('button', { name: 'Send' }).focus()
    fireEvent.change(screen.getByLabelText('Message'), { target: { value: 'hello' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send' }))
    expect(document.activeElement).toBe(screen.getByLabelText('Message'))
  })
})
