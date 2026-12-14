import { useEffect } from 'react'
import { Link, Outlet } from 'react-router'
import { pingHealth } from '../api/health'
import { ThemeToggle } from '../components/theme-toggle'
import { WaitlistBanner } from '../components/waitlist-banner'

export function RootLayout() {
  useEffect(() => {
    void pingHealth()
  }, [])

  return (
    <div className="min-h-screen">
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-page items-center justify-between p-gutter">
          <Link to="/" className="font-display text-2xl text-accent">
            Cerlume
          </Link>
          <nav aria-label="Site" className="flex items-center gap-4">
            <Link to="/chat" className="text-sm text-muted">
              Chat
            </Link>
            <Link to="/dashboard" className="text-sm text-muted">
              Dashboard
            </Link>
            <ThemeToggle />
          </nav>
        </div>
      </header>
      <WaitlistBanner />
      <main className="mx-auto max-w-page p-gutter">
        <Outlet />
      </main>
    </div>
  )
}
