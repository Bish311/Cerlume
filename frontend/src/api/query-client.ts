import { QueryClient } from '@tanstack/react-query'
import { ApiError } from './client'

const MAX_RETRIES = 2
const CLIENT_ERROR_FLOOR = 400
const SERVER_ERROR_FLOOR = 500

function shouldRetry(failures: number, error: Error): boolean {
  if (error instanceof ApiError && error.status >= CLIENT_ERROR_FLOOR && error.status < SERVER_ERROR_FLOOR) {
    return false
  }
  return failures < MAX_RETRIES
}

export const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: shouldRetry, refetchOnWindowFocus: false } },
})
