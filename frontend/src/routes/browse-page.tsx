import { HomeView } from '../components/home-view'
import { SearchResults } from '../components/search-results'
import { useBrowse } from '../lib/browse-context'

export function BrowsePage() {
  const { search } = useBrowse()
  return search.isIdle ? <HomeView /> : <SearchResults />
}
