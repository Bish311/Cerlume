import { useRef } from 'react'
import { Link } from 'react-router'
import { useBrowse } from '../lib/browse-context'
import { chipsFromResponse, menuFilters, type Chip } from '../lib/filter-chips'
import { formatFound } from '../lib/format'
import { isSignInRequired } from '../lib/quota'
import { productsOf } from '../lib/search-products'
import { FilterChips } from './filter-chips'
import { FilterPanel } from './filter-panel'
import { ProductGrid } from './product-grid'
import { GridSkeleton, LOADING_TEXT } from './skeletons'
import { ViewState } from './view-state'

const SKELETON_COUNT = 10
const NO_MATCH = 'No products matched your search'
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
  const hint = filtered ? HINT_WITH_FILTERS : wordsHint

  let announced = ''
  if (search.isPending) {
    announced = LOADING_TEXT
  } else if (search.data && !search.isError && !browse.signInNeeded) {
    const count = search.data.hits.length
    announced = count === 0 ? NO_MATCH : formatFound(count)
  }

  function remove(field: Chip['field']) {
    row.current?.focus()
    browse.removeChip(field)
  }

  return (
    <div className="flex flex-col gap-6 md:gap-8">
      <h1 className="sr-only">Search results</h1>
      <p role="status" className="sr-only">
        {announced}
      </p>
      <div ref={row} tabIndex={-1} role="group" aria-label="Search filters" className="flex flex-wrap items-start gap-2">
        {!rejected && (
          <>
            <FilterChips chips={chips} onRemove={remove} />
            <FilterPanel filters={menuFilters(query.filters, readout?.parsed)} onChange={browse.setFilter} />
          </>
        )}
      </div>
      {!browse.signInNeeded && (
        <ViewState
          query={search}
          empty={NO_MATCH}
          emptyHint={
            <>
              {hint && `${hint} `}
              <Link to="/all" className="font-semibold text-accent">
                See all products
              </Link>
            </>
          }
          isEmpty={(response) => response.hits.length === 0}
          loading={<GridSkeleton count={SKELETON_COUNT} silent />}
        >
          {(response) => <ProductGrid products={productsOf(response.hits)} />}
        </ViewState>
      )}
    </div>
  )
}
