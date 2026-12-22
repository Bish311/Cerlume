import type { FocusEvent } from 'react'
import { Link } from 'react-router'
import type { DepartmentShelf } from '../api/types'
import { SHELF_CLASS, SHELF_HEADER_CLASS, SHELF_ITEM_CLASS } from '../lib/ui-classes'
import { ProductCard } from './product-card'

function reveal(event: FocusEvent<HTMLLIElement>) {
  if (event.target.matches(':focus-visible')) {
    event.currentTarget.scrollIntoView({ block: 'nearest', inline: 'nearest' })
  }
}

export function ProductShelf({ department }: { department: DepartmentShelf }) {
  const headingId = `shelf-${department.slug}`
  return (
    <section aria-labelledby={headingId}>
      <div className={SHELF_HEADER_CLASS}>
        <h2 id={headingId} className="text-2xl font-bold tracking-tight">
          {department.name}
        </h2>
        <Link
          to={`/d/${department.slug}`}
          aria-label={`See all ${department.name}`}
          className="inline-flex min-h-11 shrink-0 items-center font-semibold text-accent"
        >
          See all
        </Link>
      </div>
      <ul className={SHELF_CLASS}>
        {department.items.map((product) => (
          <li key={product.id} onFocus={reveal} className={SHELF_ITEM_CLASS}>
            <ProductCard product={product} />
          </li>
        ))}
      </ul>
    </section>
  )
}
