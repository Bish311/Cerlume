import { cleanup, fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { send, turn } from '../test/chat-fixtures'
import { ADMIN_SESSION, DEMO_SESSION, fakeSupabase, liveSupabase } from '../test/fake-supabase'
import { renderApp } from '../test/render-app'
import { sentJson } from '../test/request'
import { emit } from '../test/search-app'

vi.mock('../lib/supabase', async () => {
  const { liveSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => liveSupabase.current, sendCode: vi.fn(), verifyCode: vi.fn() }
})

const QUESTION = 'Bish1 asks about oak desks'
const ANSWER = 'Bish1 private oak desk fits'

let bodies: unknown[] = []
let signals: (AbortSignal | null | undefined)[] = []
let answering = true

function open(session: unknown, path: string) {
  liveSupabase.current = fakeSupabase(session)
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => {
      if (!url.endsWith('/api/chat')) {
        return Promise.resolve(Response.json({ departments: [] }))
      }
      bodies.push(sentJson(init))
      signals.push(init?.signal)
      return answering ? Promise.resolve(new Response(turn(ANSWER))) : new Promise<Response>(() => undefined)
    }),
  )
  renderApp(path)
}

beforeEach(() => {
  bodies = []
  signals = []
  answering = true
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('what is on screen when the user changes', () => {
  it.each([
    ['another user', ADMIN_SESSION],
    ['nobody', null],
  ])('drops the chat and its history for %s', async (_name, next) => {
    open(DEMO_SESSION, '/chat')
    send(QUESTION)
    await screen.findByText(ANSWER)
    emit(next ? 'SIGNED_IN' : 'SIGNED_OUT', next)
    expect(screen.queryByText(QUESTION)).toBeNull()
    expect(screen.queryByText(ANSWER)).toBeNull()
    send('Bishwayan2 asks about chairs')
    await screen.findByText(ANSWER)
    expect(bodies.at(-1)).toEqual({ message: 'Bishwayan2 asks about chairs', history: [] })
  })

  it('aborts an answer that is still running', async () => {
    answering = false
    open(DEMO_SESSION, '/chat')
    send(QUESTION)
    await vi.waitFor(() => {
      expect(signals[0]?.aborted).toBe(false)
    })
    emit('SIGNED_IN', ADMIN_SESSION)
    expect(signals[0]?.aborted).toBe(true)
  })

  it('empties the upload form', async () => {
    open(DEMO_SESSION, '/dashboard/upload')
    fireEvent.change(await screen.findByLabelText('Title'), { target: { value: 'Bish1 walnut chair' } })
    emit('SIGNED_IN', ADMIN_SESSION)
    const title = await screen.findByLabelText<HTMLInputElement>('Title')
    expect(title.value).toBe('')
  })

  it('keeps a signed-out chat on sign in', async () => {
    open(null, '/chat')
    send(QUESTION)
    await screen.findByText(ANSWER)
    emit('SIGNED_IN', DEMO_SESSION)
    expect(screen.getByText(QUESTION)).toBeTruthy()
    send('and chairs')
    await vi.waitFor(() => {
      expect(bodies).toHaveLength(2)
    })
    expect(bodies[1]).toMatchObject({ history: [{ content: QUESTION }, { content: ANSWER }] })
  })
})
