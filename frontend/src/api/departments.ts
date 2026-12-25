import { useQuery } from '@tanstack/react-query'
import { optionalToken } from './auth'
import { apiFetch } from './client'
import { isDepartmentList } from './guards'

const FRESH_MS = 5 * 60_000

export async function fetchDepartments() {
  return apiFetch('/api/departments', {}, isDepartmentList, await optionalToken())
}

export function useDepartments() {
  return useQuery({
    queryKey: ['products', 'departments'],
    queryFn: fetchDepartments,
    staleTime: FRESH_MS,
  })
}
