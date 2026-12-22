import type { FocusEvent } from 'react'
import { Link } from 'react-router'
import type { DepartmentShelf } from '../api/types'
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
      <div className="mb-1 flex items-center justify-between gap-gutter">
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
      <ul className="-mx-1 flex snap-x scroll-px-1 gap-3 overflow-x-auto p-1 scrollbar-thin scrollbar-thumb-line scrollbar-track-transparent sm:gap-4">
        {department.items.map((product) => (
          <li key={product.id} onFocus={reveal} className="w-2/5 shrink-0 snap-start sm:w-[21%] lg:w-[14.6%]">
            <ProductCard product={product} />
          </li>
        ))}
      </ul>
    </section>
  )
}
