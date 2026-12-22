import { FilterBar } from '../components/filter-bar'
import { FilterChips } from '../components/filter-chips'
import { HomeView } from '../components/home-view'
import { ProductGrid } from '../components/product-grid'
import { ViewState } from '../components/view-state'
import { chipsFromResponse } from '../lib/filter-chips'
import { useBrowse } from '../lib/browse-context'
import { productsOf } from '../lib/search-products'
import { buttonClass } from '../lib/ui-classes'

export function BrowsePage() {
  const browse = useBrowse()
  const { search, query } = browse

  if (search.isIdle) {
    return <HomeView />
  }
  return (
    <div className="flex flex-col gap-gutter">
      <FilterBar filters={query.filters} onChange={browse.setFilter} />
      {search.data && (
        <FilterChips
          chips={chipsFromResponse(search.data.parsed, search.data.relaxed)}
          onRemove={browse.removeChip}
        />
      )}
      <button type="button" onClick={browse.reset} className={`self-start ${buttonClass('quiet', 'sm')}`}>
        Back to all products
      </button>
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
