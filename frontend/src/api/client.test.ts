import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiFetch } from './client'

const BASE = 'http://localhost:8000'

beforeEach(() => {
  vi.stubEnv('VITE_API_BASE_URL', BASE)
})

afterEach(() => {
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

function stubResponse(response: Response): ReturnType<typeof vi.fn> {
  const stub = vi.fn().mockResolvedValue(response)
  vi.stubGlobal('fetch', stub)
  return stub
}

describe('apiFetch', () => {
  it('maps a 429 json body to an ApiError', async () => {
    stubResponse(
      Response.json(
        { error: 'rate_limited', message: 'slow down', trace_id: 'trace-bish1' },
        { status: 429 },
      ),
    )
    const failure: unknown = await apiFetch('/api/search', {}).catch((error: unknown) => error)
    expect(failure).toBeInstanceOf(ApiError)
    expect(failure).toMatchObject({
      status: 429,
      code: 'rate_limited',
      message: 'slow down',
      traceId: 'trace-bish1',
    })
  })

  it('falls back to the trace header when the error body is not json', async () => {
    stubResponse(new Response('bad gateway', { status: 502, headers: { 'X-Trace-Id': 'abc' } }))
    await expect(apiFetch('/api/products', {})).rejects.toMatchObject({
      status: 502,
      code: 'http_error',
      traceId: 'abc',
    })
  })

  it('sends the bearer token and returns the parsed body', async () => {
    const stub = stubResponse(Response.json({ ok: true }))
    const body = await apiFetch<{ ok: boolean }>('/api/products', { method: 'GET' }, 'jwt-bish1')
    expect(body).toEqual({ ok: true })
    const [url, init] = stub.mock.calls[0] as [string, RequestInit]
    expect(url).toBe(`${BASE}/api/products`)
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer jwt-bish1')
  })
})
