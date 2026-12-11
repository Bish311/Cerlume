import { afterEach, describe, expect, it, vi } from 'vitest'
import { pingHealth } from './health'

afterEach(() => {
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('pingHealth', () => {
  it('requests the health endpoint of the configured api', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
    const fetchStub = vi.fn().mockResolvedValue(new Response('{}'))
    vi.stubGlobal('fetch', fetchStub)
    await pingHealth()
    expect(fetchStub).toHaveBeenCalledWith('http://localhost:8000/api/health')
  })

  it('resolves when the request fails', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')))
    await expect(pingHealth()).resolves.toBeUndefined()
  })
})
