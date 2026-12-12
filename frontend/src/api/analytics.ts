import { useQuery } from '@tanstack/react-query'
import { apiFetch } from './client'
import type { AnalyticsSummary } from './types'

export function useAnalyticsSummary(token?: string) {
  return useQuery({
    queryKey: ['analytics', 'summary'],
    queryFn: () => apiFetch<AnalyticsSummary>('/api/analytics/summary', {}, token),
  })
}
