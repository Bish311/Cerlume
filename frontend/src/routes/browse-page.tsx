import { HomeView } from '../components/home-view'
import { LoadingStatus } from '../components/loading-status'
import { PageTitle } from '../components/page-title'
import { SearchResults } from '../components/search-results'
import { useBrowse } from '../lib/browse-context'

export function BrowsePage() {
  const { search, submitted, restoring } = useBrowse()
  const searched = submitted?.text.trim() || 'Photo search'
  if (restoring) {
    return <LoadingStatus />
  }
  return (
    <>
      <PageTitle name={search.isIdle ? undefined : searched} />
      {search.isIdle ? <HomeView /> : <SearchResults />}
    </>
  )
}
