import { useEffect } from 'react'
import { Link, Outlet, ScrollRestoration, type Location } from 'react-router'
import { pingHealth } from '../api/health'
import { BrowseProvider } from '../components/browse-provider'
import { SiteHeader } from '../components/site-header'
import { ThemeSelect } from '../components/theme-select'
import { WaitlistBanner } from '../components/waitlist-banner'
import { useBrowse } from '../lib/browse-context'
import { useFocusOnNavigate } from '../lib/use-focus-on-navigate'

function scrollKey(location: Location) {
  return location.key === 'default' ? `${location.pathname}${location.search}${location.hash}` : location.key
}

function RestoreScroll() {
  const { restoring } = useBrowse()
  return restoring ? null : <ScrollRestoration getKey={scrollKey} />
}

export function RootLayout() {
  const content = useFocusOnNavigate()

  useEffect(() => {
    void pingHealth()
  }, [])

  return (
    <BrowseProvider>
      <div className="flex min-h-screen flex-col">
        <SiteHeader />
        <WaitlistBanner />
        <main ref={content} id="content" tabIndex={-1} className="focus-visible:outline-none mx-auto w-full max-w-page flex-1 scroll-mt-32.5 p-gutter **:focus-visible:scroll-mt-34 **:focus-visible:scroll-mb-1 sm:scroll-mt-19.5 sm:**:focus-visible:scroll-mt-21 unstuck:scroll-mt-0 unstuck:**:focus-visible:scroll-mt-1">
          <Outlet />
        </main>
        <footer className="mx-auto flex w-full max-w-page flex-wrap items-center justify-between gap-4 p-gutter">
          <ThemeSelect />
          <Link to="/all" className="inline-flex min-h-11 items-center text-accent">
            See all products
          </Link>
        </footer>
        <RestoreScroll />
      </div>
    </BrowseProvider>
  )
}
