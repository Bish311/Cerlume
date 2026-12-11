import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiBaseUrl } from './config'
import { ConfigError } from './errors'

afterEach(() => {
  vi.unstubAllEnvs()
})

describe('apiBaseUrl', () => {
  it('returns the configured base url', () => {
    vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
    expect(apiBaseUrl()).toBe('http://localhost:8000')
  })

  it('throws ConfigError when the base url is missing', () => {
    vi.stubEnv('VITE_API_BASE_URL', '')
    expect(() => apiBaseUrl()).toThrow(ConfigError)
  })
})
