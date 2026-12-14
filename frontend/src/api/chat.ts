import { optionalToken } from './auth'
import { apiRequest } from './client'
import { readSse, type OnEvent } from './sse-reader'
import type { ChatRequest } from './types'

export async function streamChat(
  req: ChatRequest,
  onEvent: OnEvent,
  signal?: AbortSignal,
): Promise<void> {
  const init = {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
    signal,
  }
  await readSse(await apiRequest('/api/chat', init, await optionalToken()), onEvent)
}
