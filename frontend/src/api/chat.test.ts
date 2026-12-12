import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { streamChat } from './chat'

beforeEach(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('streamChat', () => {
  it('posts json and passes the abort signal to fetch', async () => {
    const stub = vi.fn().mockResolvedValue(new Response('event: done\ndata: {}\n\n'))
    vi.stubGlobal('fetch', stub)
    const controller = new AbortController()
    await streamChat({ message: 'lamps', history: [] }, () => undefined, controller.signal)
    const [url, init] = stub.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('http://localhost:8000/api/chat')
    expect(init.signal).toBe(controller.signal)
    expect(init.body).toBe('{"message":"lamps","history":[]}')
  })
})
