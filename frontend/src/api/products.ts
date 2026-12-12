import { useQuery } from '@tanstack/react-query'
import { apiFetch } from './client'
import type { Product, ProductPage } from './types'

export function useProducts(limit: number, offset: number) {
  return useQuery({
    queryKey: ['products', limit, offset],
    queryFn: () => {
      const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
      return apiFetch<ProductPage>(`/api/products?${params.toString()}`, {})
    },
  })
}

export function useProduct(id: string) {
  return useQuery({
    queryKey: ['product', id],
    queryFn: () => apiFetch<Product>(`/api/products/${encodeURIComponent(id)}`, {}),
  })
}
