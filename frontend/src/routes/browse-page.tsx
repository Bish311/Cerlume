import { HomeView } from '../components/home-view'
import { PageTitle } from '../components/page-title'
import { SearchResults } from '../components/search-results'
import { useBrowse } from '../lib/browse-context'

export function BrowsePage() {
  const { search, submitted } = useBrowse()
  const searched = submitted?.text.trim() || 'Photo search'
  return (
    <>
      <PageTitle name={search.isIdle ? undefined : searched} />
      {search.isIdle ? <HomeView /> : <SearchResults />}
    </>
  )
}
