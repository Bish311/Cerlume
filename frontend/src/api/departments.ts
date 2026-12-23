import { useQuery } from '@tanstack/react-query'
import { optionalToken } from './auth'
import { apiFetch } from './client'
import { isDepartmentList } from './guards'

export async function fetchDepartments() {
  return apiFetch('/api/departments', {}, isDepartmentList, await optionalToken())
}

export function useDepartments() {
  return useQuery({
    queryKey: ['products', 'departments'],
    queryFn: fetchDepartments,
  })
}
