import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiFetch, apiRequest, apiStream, quotaCodeOf } from './client'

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

function isOk(value: unknown): value is { ok: boolean } {
  return typeof value === 'object' && value !== null && 'ok' in value && typeof value.ok === 'boolean'
}

describe('apiFetch', () => {
  it('throws invalid_response when the guard rejects the body', async () => {
    stubResponse(Response.json({ ok: 'yes' }))
    await expect(apiFetch('/api/products', {}, isOk)).rejects.toMatchObject({
      name: 'ApiError',
      status: 200,
      code: 'invalid_response',
    })
  })

  it('maps a 429 json body to an ApiError', async () => {
    stubResponse(
      Response.json(
        { error: 'rate_limited', message: 'slow down', trace_id: 'trace-bish1' },
        { status: 429 },
      ),
    )
    const failure: unknown = await apiFetch('/api/search', {}, isOk).catch((error: unknown) => error)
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
    await expect(apiFetch('/api/products', {}, isOk)).rejects.toMatchObject({
      status: 502,
      code: 'http_error',
      traceId: 'abc',
    })
  })

  it('sends the bearer token and returns the parsed body', async () => {
    const stub = stubResponse(Response.json({ ok: true }))
    const body = await apiFetch('/api/products', { method: 'GET' }, isOk, 'jwt-bish1')
    expect(body).toEqual({ ok: true })
    const [url, init] = stub.mock.calls[0] as [string, RequestInit]
    expect(url).toBe(`${BASE}/api/products`)
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer jwt-bish1')
  })
})

describe('network failures', () => {
  it('maps a failed fetch to a friendly ApiError', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    await expect(apiRequest('/api/products', {})).rejects.toMatchObject({
      status: 0,
      code: 'network_error',
      message: 'Could not reach the server',
    })
  })

  it('lets an abort through untouched', async () => {
    const aborted = new DOMException('aborted', 'AbortError')
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(aborted))
    await expect(apiRequest('/api/products', {})).rejects.toBe(aborted)
  })
})

describe('apiStream', () => {
  it('sends the bearer token and hands each event to the callback', async () => {
    const frames = 'event: step\ndata: {"step":"validate"}\n\nevent: done\ndata: {"product_id":"p1"}\n\n'
    const stub = stubResponse(new Response(frames))
    const events: [string, unknown][] = []
    await apiStream('/api/products', { method: 'POST' }, 'jwt-bish1', (event, data) => {
      events.push([event, data])
    })
    expect(events).toEqual([
      ['step', { step: 'validate' }],
      ['done', { product_id: 'p1' }],
    ])
    const [, init] = stub.mock.calls[0] as [string, RequestInit]
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer jwt-bish1')
  })

  it('rejects with the api error before any event on a 409', async () => {
    const body = { error: 'duplicate_image', message: 'already uploaded', trace_id: 't9' }
    stubResponse(Response.json(body, { status: 409 }))
    const onEvent = vi.fn()
    await expect(apiStream('/api/products', {}, 'jwt', onEvent)).rejects.toMatchObject({
      status: 409,
      message: 'already uploaded',
    })
    expect(onEvent).not.toHaveBeenCalled()
  })
})

describe('apiRequest', () => {
  it('resolves for an empty 204 response', async () => {
    stubResponse(new Response(null, { status: 204 }))
    const response = await apiRequest('/api/products/p1', { method: 'DELETE' }, 'jwt')
    expect(response.status).toBe(204)
  })
})

describe('quota codes', () => {
  it('types the four known codes and leaves unknown ones undefined', () => {
    const codes = ['sign_in_required', 'waitlisted_quota', 'daily_quota', 'waitlisted']
    for (const code of codes) {
      expect(quotaCodeOf(code)).toBe(code)
      expect(new ApiError(429, code, 'x', 't').quotaCode).toBe(code)
    }
    expect(quotaCodeOf('rate_limited')).toBeUndefined()
    expect(new ApiError(500, 'internal_error', 'x', 't').quotaCode).toBeUndefined()
  })
})
