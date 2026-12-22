import { useQuery } from '@tanstack/react-query'
import { optionalToken, requireToken } from './auth'
import { apiFetch } from './client'
import { isProduct, isProductPage } from './guards'
import type { DepartmentSlug } from './types'

export async function fetchProducts(limit: number, offset: number, department?: DepartmentSlug) {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  if (department) {
    params.set('department', department)
  }
  return apiFetch(`/api/products?${params.toString()}`, {}, isProductPage, await optionalToken())
}

export async function fetchMyProducts(limit: number, offset: number) {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset), mine: 'true' })
  return apiFetch(`/api/products?${params.toString()}`, {}, isProductPage, await requireToken())
}

export async function fetchProduct(id: string) {
  return apiFetch(`/api/products/${encodeURIComponent(id)}`, {}, isProduct, await optionalToken())
}

export function useProducts(limit: number, offset: number, department?: DepartmentSlug) {
  return useQuery({
    queryKey: ['products', limit, offset, department],
    queryFn: () => fetchProducts(limit, offset, department),
  })
}

export function useProduct(id: string) {
  return useQuery({
    queryKey: ['product', id],
    queryFn: () => fetchProduct(id),
  })
}

export function useMyProducts(limit: number, offset: number) {
  return useQuery({
    queryKey: ['products', 'mine', limit, offset],
    queryFn: () => fetchMyProducts(limit, offset),
  })
}
