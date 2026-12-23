import type { DepartmentList } from '../api/types'

export function findDepartment(list: DepartmentList, slug: string | undefined) {
  for (const department of list.departments) {
    if (department.slug === slug) {
      return department
    }
  }
  return undefined
}
