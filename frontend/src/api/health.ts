import { apiBaseUrl } from '../lib/config'

export async function pingHealth(): Promise<void> {
  try {
    await fetch(`${apiBaseUrl()}/api/health`)
  } catch {
    return
  }
}
