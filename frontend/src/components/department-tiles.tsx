import { Link } from 'react-router'
import type { DepartmentShelf } from '../api/types'
import { ProductPhoto } from './product-photo'

export function DepartmentTiles({ departments }: { departments: DepartmentShelf[] }) {
  return (
    <nav aria-label="Departments">
      <ul className="grid grid-cols-3 gap-x-3 gap-y-4 sm:grid-cols-5 sm:gap-x-4 lg:grid-cols-9">
        {departments.map((department) => (
          <li key={department.slug}>
            <Link to={`/d/${department.slug}`} className="group flex flex-col gap-2 text-center text-sm font-semibold">
              <ProductPhoto src={department.cover.image_url} alt="" loading="eager" />
              <span className="group-hover:underline">{department.name}</span>
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
