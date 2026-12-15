import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { requireToken } from './auth'
import { apiFetch, apiRequest } from './client'
import { isArrayOf, isWaitlistEntry } from './guards'
import type { WaitlistEntry } from './types'

const WAITLIST_KEY = ['waitlist']

function isWaitlist(value: unknown): value is WaitlistEntry[] {
  return isArrayOf(value, isWaitlistEntry)
}

export function useWaitlist() {
  return useQuery({
    queryKey: WAITLIST_KEY,
    queryFn: async () => apiFetch('/api/admin/waitlist', {}, isWaitlist, await requireToken()),
  })
}

export function useApproveUser() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (entry: WaitlistEntry) => {
      const token = await requireToken()
      await apiRequest(`/api/admin/waitlist/${encodeURIComponent(entry.id)}/approve`, { method: 'POST' }, token)
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: WAITLIST_KEY }),
  })
}
