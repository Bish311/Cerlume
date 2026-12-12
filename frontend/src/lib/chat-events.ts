export interface ChatTurn {
  role: 'user' | 'assistant'
  content: string
}

export interface ChatRequest {
  message: string
  history: ChatTurn[]
}

export interface ToolStatus {
  tool: string
  query?: string | null
  price_max_cents?: number | null
  result_count?: number | null
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

export function isToolStatus(value: unknown): value is ToolStatus {
  return isRecord(value) && typeof value.tool === 'string'
}

export function answerText(value: unknown): string | null {
  return isRecord(value) && typeof value.text === 'string' ? value.text : null
}

export function chatFailure(value: unknown): { code: string; message: string } {
  if (isRecord(value) && typeof value.error === 'string' && typeof value.message === 'string') {
    return { code: value.error, message: value.message }
  }
  return { code: 'internal_error', message: 'Something went wrong' }
}
