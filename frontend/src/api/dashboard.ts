import { useMutation, useQueryClient } from '@tanstack/react-query'
import { requireToken } from './auth'
import { apiRequest, apiStream } from './client'
import { useUnauthorizedRedirect } from '../lib/use-unauthorized-redirect'
import type { OnEvent } from './sse-reader'
import type { ProductPatch } from './types'

export function uploadProduct(form: FormData, token: string, onEvent: OnEvent): Promise<void> {
  return apiStream('/api/products', { method: 'POST', body: form }, token, onEvent)
}

export function patchProduct(
  id: string,
  body: ProductPatch,
  token: string,
  onEvent: OnEvent,
): Promise<void> {
  const init = {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }
  return apiStream(`/api/products/${encodeURIComponent(id)}`, init, token, onEvent)
}

export function useDeleteProduct() {
  const queryClient = useQueryClient()
  const redirectIfUnauthorized = useUnauthorizedRedirect()
  return useMutation({
    mutationFn: async (id: string) => {
      const token = await requireToken()
      await apiRequest(`/api/products/${encodeURIComponent(id)}`, { method: 'DELETE' }, token)
    },
    onError: redirectIfUnauthorized,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['products'] }),
  })
}
