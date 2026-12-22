import { useEffect } from 'react'
import { Link, Outlet } from 'react-router'
import { pingHealth } from '../api/health'
import { BrowseProvider } from '../components/browse-provider'
import { ThemeSelect } from '../components/theme-select'
import { WaitlistBanner } from '../components/waitlist-banner'

export function RootLayout() {
  useEffect(() => {
    void pingHealth()
  }, [])

  return (
    <BrowseProvider>
      <div className="flex min-h-screen flex-col">
        <header className="border-b border-line bg-surface">
          <div className="mx-auto flex max-w-page items-center justify-between p-gutter">
            <Link to="/" className="font-bold tracking-tight text-2xl text-accent">
              Cerlume
            </Link>
            <nav aria-label="Site" className="flex items-center gap-4">
              <Link to="/chat" className="text-sm text-muted">
                Chat
              </Link>
              <Link to="/dashboard" className="text-sm text-muted">
                Dashboard
              </Link>
            </nav>
          </div>
        </header>
        <WaitlistBanner />
        <main className="mx-auto w-full max-w-page flex-1 p-gutter">
          <Outlet />
        </main>
        <footer className="mx-auto flex w-full max-w-page p-gutter">
          <ThemeSelect />
        </footer>
      </div>
    </BrowseProvider>
  )
}
