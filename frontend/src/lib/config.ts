import { ConfigError } from './errors'

export function apiBaseUrl(): string {
  const value = import.meta.env.VITE_API_BASE_URL
  if (!value) {
    throw new ConfigError('VITE_API_BASE_URL is not set')
  }
  return value
}
