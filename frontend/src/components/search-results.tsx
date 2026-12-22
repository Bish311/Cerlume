import { useRef } from 'react'
import { useBrowse } from '../lib/browse-context'
import { chipsFromResponse, type Chip } from '../lib/filter-chips'
import { isSignInRequired } from '../lib/quota'
import { productsOf } from '../lib/search-products'
import { FilterChips } from './filter-chips'
import { FilterPanel } from './filter-panel'
import { ProductGrid } from './product-grid'
import { ViewState } from './view-state'

export function SearchResults() {
  const browse = useBrowse()
  const { search, query, readout } = browse
  const row = useRef<HTMLDivElement>(null)
  const rejected = isSignInRequired(search.error)

  function remove(field: Chip['field']) {
    row.current?.focus()
    browse.removeChip(field)
  }

  return (
    <div className="flex flex-col gap-6 md:gap-8">
      <h1 className="sr-only">Search results</h1>
      <div ref={row} tabIndex={-1} role="group" aria-label="Search filters" className="flex flex-wrap items-start gap-2">
        {!rejected && (
          <>
            <FilterChips chips={readout ? chipsFromResponse(readout.parsed, readout.relaxed) : []} onRemove={remove} />
            <FilterPanel filters={query.filters} onChange={browse.setFilter} />
          </>
        )}
      </div>
      {!browse.signInNeeded && (
        <ViewState
          query={search}
          empty="No products matched your search"
          isEmpty={(response) => response.hits.length === 0}
        >
          {(response) => <ProductGrid products={productsOf(response.hits)} />}
        </ViewState>
      )}
    </div>
  )
}
