import { useProducts } from '../api/products'
import { FilterBar } from '../components/filter-bar'
import { FilterChips } from '../components/filter-chips'
import { ImageDrop } from '../components/image-drop'
import { Pager } from '../components/pager'
import { ProductGrid } from '../components/product-grid'
import { SearchBar } from '../components/search-bar'
import { SignInPrompt } from '../components/sign-in-prompt'
import { ViewState } from '../components/view-state'
import { chipsFromResponse } from '../lib/filter-chips'
import { SEARCH_SIGN_IN_TEXT } from '../lib/quota'
import { productsOf } from '../lib/search-products'
import { buttonClass } from '../lib/ui-classes'
import { useBrowseSearch } from '../lib/use-browse-search'

const PAGE_SIZE = 24

export function BrowsePage() {
  const browse = useBrowseSearch()
  const { offset, setOffset } = browse
  const catalogue = useProducts(PAGE_SIZE, offset)
  const { search, query } = browse
  const searching = !search.isIdle

  return (
    <div className="flex flex-col gap-gutter">
      {browse.signInNeeded && <SignInPrompt message={SEARCH_SIGN_IN_TEXT} onClose={browse.closeSignIn} />}
      <SearchBar text={query.text} pending={search.isPending} onTextChange={browse.setText} onSubmit={browse.submit} />
      <ImageDrop image={query.image} onImage={browse.setImage} />
      {browse.imageError && (
        <p role="alert" className="text-danger">
          {browse.imageError}
        </p>
      )}
      <FilterBar filters={query.filters} onChange={browse.setFilter} />
      {searching ? (
        <>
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
        </>
      ) : (
        <ViewState
          query={catalogue}
          empty="No products yet"
          isEmpty={(page) => page.items.length === 0}
        >
          {(page) => (
            <>
              <ProductGrid products={page.items} />
              <Pager offset={offset} total={page.total} pageSize={PAGE_SIZE} onOffset={setOffset} />
            </>
          )}
        </ViewState>
      )}
    </div>
  )
}
