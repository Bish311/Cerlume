import { useRef } from 'react'
import { useBrowse } from '../lib/browse-context'
import { chipsFromResponse, type Chip } from '../lib/filter-chips'
import { isSignInRequired } from '../lib/quota'
import { productsOf } from '../lib/search-products'
import { FilterChips } from './filter-chips'
import { FilterPanel } from './filter-panel'
import { ProductGrid } from './product-grid'
import { GridSkeleton } from './skeletons'
import { ViewState } from './view-state'

const SKELETON_COUNT = 10
const HINT_WITH_FILTERS = 'Try fewer words, or remove one of the filters above.'
const HINT_WORDS_ONLY = 'Try fewer words.'

export function SearchResults() {
  const browse = useBrowse()
  const { search, query, readout, submitted } = browse
  const row = useRef<HTMLDivElement>(null)
  const rejected = isSignInRequired(search.error)
  const chips = readout ? chipsFromResponse(readout.parsed, readout.relaxed) : []
  const filtered = chips.length > 0 || chipsFromResponse(query.filters, []).length > 0
  const wordsHint = submitted?.text.trim() ? HINT_WORDS_ONLY : undefined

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
            <FilterChips chips={chips} onRemove={remove} />
            <FilterPanel filters={query.filters} onChange={browse.setFilter} />
          </>
        )}
      </div>
      {!browse.signInNeeded && (
        <ViewState
          query={search}
          empty="No products matched your search"
          emptyHint={filtered ? HINT_WITH_FILTERS : wordsHint}
          isEmpty={(response) => response.hits.length === 0}
          loading={<GridSkeleton count={SKELETON_COUNT} />}
        >
          {(response) => <ProductGrid products={productsOf(response.hits)} />}
        </ViewState>
      )}
    </div>
  )
}
