import { Link } from 'react-router'
import type { DepartmentShelf } from '../api/types'
import { TILE_COLUMN_CLASS, TILE_ROW_CLASS } from '../lib/ui-classes'
import { ProductPhoto } from './product-photo'

export function DepartmentTiles({ departments }: { departments: DepartmentShelf[] }) {
  return (
    <nav aria-label="Departments">
      <ul className={TILE_ROW_CLASS}>
        {departments.map((department) => (
          <li key={department.slug}>
            <Link to={`/d/${department.slug}`} className={`group ${TILE_COLUMN_CLASS} text-center text-sm font-semibold`}>
              <ProductPhoto src={department.cover.card_image_url} alt="" loading="eager" />
              <span className="group-hover:underline">{department.name}</span>
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
