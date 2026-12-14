import { apiBaseUrl } from '../lib/config'
import { readSse, type OnEvent } from './sse-reader'

const TRACE_HEADER = 'X-Trace-Id'
const FALLBACK_CODE = 'http_error'
const NETWORK_CODE = 'network_error'
const INVALID_CODE = 'invalid_response'
const INVALID_MESSAGE = 'The server sent an unexpected response'
const NETWORK_MESSAGE = 'Could not reach the server'

const QUOTA_CODES = ['sign_in_required', 'waitlisted_quota', 'daily_quota', 'waitlisted'] as const

export type QuotaCode = (typeof QUOTA_CODES)[number]

export function quotaCodeOf(code: string): QuotaCode | undefined {
  for (const known of QUOTA_CODES) {
    if (known === code) {
      return known
    }
  }
  return undefined
}

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly quotaCode: QuotaCode | undefined
  readonly traceId: string

  constructor(status: number, code: string, message: string, traceId: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.quotaCode = quotaCodeOf(code)
    this.traceId = traceId
  }
}

interface ErrorBody {
  error: string
  message: string
  trace_id: string
}

function isErrorBody(value: unknown): value is ErrorBody {
  return (
    typeof value === 'object' &&
    value !== null &&
    'error' in value &&
    typeof value.error === 'string' &&
    'message' in value &&
    typeof value.message === 'string' &&
    'trace_id' in value &&
    typeof value.trace_id === 'string'
  )
}

async function toApiError(response: Response): Promise<ApiError> {
  const headerTrace = response.headers.get(TRACE_HEADER) ?? ''
  try {
    const body: unknown = await response.json()
    if (isErrorBody(body)) {
      return new ApiError(response.status, body.error, body.message, body.trace_id)
    }
  } catch (error) {
    if (!(error instanceof SyntaxError)) {
      throw error
    }
  }
  return new ApiError(response.status, FALLBACK_CODE, response.statusText, headerTrace)
}

async function send(url: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(url, init)
  } catch (error) {
    if (error instanceof TypeError) {
      throw new ApiError(0, NETWORK_CODE, NETWORK_MESSAGE, '')
    }
    throw error
  }
}

export async function apiRequest(path: string, init: RequestInit, token?: string): Promise<Response> {
  const headers = new Headers(init.headers)
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  const response = await send(`${apiBaseUrl()}${path}`, { ...init, headers })
  if (!response.ok) {
    throw await toApiError(response)
  }
  return response
}

export async function apiFetch<T>(
  path: string,
  init: RequestInit,
  isT: (value: unknown) => value is T,
  token?: string,
): Promise<T> {
  const response = await apiRequest(path, init, token)
  const body: unknown = await response.json()
  if (!isT(body)) {
    throw new ApiError(response.status, INVALID_CODE, INVALID_MESSAGE, response.headers.get(TRACE_HEADER) ?? '')
  }
  return body
}

export async function apiStream(
  path: string,
  init: RequestInit,
  token: string,
  onEvent: OnEvent,
): Promise<void> {
  await readSse(await apiRequest(path, init, token), onEvent)
}
