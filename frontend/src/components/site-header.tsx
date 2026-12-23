import type { MouseEvent } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router'
import { useBrowse } from '../lib/browse-context'
import { FROM_HEADER_SEARCH } from '../lib/use-focus-on-navigate'
import { SearchBar } from './search-bar'

const NAV_LINK_CLASS = 'inline-flex min-h-11 items-center text-fg'

export function SiteHeader() {
  const browse = useBrowse()
  const { pathname } = useLocation()
  const navigate = useNavigate()

  function submit() {
    browse.submit()
    if (!browse.query.text.trim() && !browse.query.image) {
      return
    }
    if (pathname === '/') {
      window.scrollTo(0, 0)
    } else {
      void navigate('/', { state: FROM_HEADER_SEARCH })
    }
  }

  function clearOnLogo(event: MouseEvent) {
    const elsewhere = event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0
    if (!elsewhere) {
      browse.reset()
    }
  }

  return (
    <header className="sticky top-0 z-10 bg-bg unstuck:static">
      <a href="#content" className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:bg-bg focus:p-2 focus:text-accent">
        Skip to content
      </a>
      <div className="mx-auto flex max-w-page flex-wrap items-center gap-x-6 gap-y-2 p-gutter">
        <Link to="/" onClick={clearOnLogo} className="font-bold tracking-tight text-2xl text-accent">
          Cerlume
        </Link>
        <div className="order-last w-full sm:order-none sm:w-auto sm:flex-1">
          <SearchBar
            text={browse.query.text}
            pending={browse.search.isPending}
            image={browse.query.image}
            onTextChange={browse.setText}
            onSubmit={submit}
            onImage={browse.setImage}
          />
          {browse.imageError && (
            <p role="alert" className="text-danger">
              {browse.imageError}
            </p>
          )}
        </div>
        <nav aria-label="Site" className="ml-auto flex items-center gap-6">
          <NavLink to="/chat" className={NAV_LINK_CLASS}>
            Chat
          </NavLink>
          <NavLink to="/dashboard" className={NAV_LINK_CLASS}>
            Account
          </NavLink>
        </nav>
      </div>
    </header>
  )
}
