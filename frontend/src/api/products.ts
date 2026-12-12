import { useQuery } from '@tanstack/react-query'
import { apiFetch } from './client'
import { isProduct, isProductPage } from './guards'

export function useProducts(limit: number, offset: number) {
  return useQuery({
    queryKey: ['products', limit, offset],
    queryFn: () => {
      const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
      return apiFetch(`/api/products?${params.toString()}`, {}, isProductPage)
    },
  })
}

export function useProduct(id: string) {
  return useQuery({
    queryKey: ['product', id],
    queryFn: () => apiFetch(`/api/products/${encodeURIComponent(id)}`, {}, isProduct),
  })
}
