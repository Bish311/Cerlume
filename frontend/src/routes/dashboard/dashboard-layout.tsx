import { NavLink, Outlet } from 'react-router'
import { useSession, useSignOut } from '../../api/auth'
import { hasRole, isAdmin } from '../../lib/ownership'

const LINK_CLASS = ({ isActive }: { isActive: boolean }) =>
  `rounded-chip border px-3 py-1 text-sm ${isActive ? 'border-accent text-accent' : 'border-line text-muted'}`

export function DashboardLayout() {
  const signOut = useSignOut()
  const { session } = useSession()
  return (
    <div className="flex flex-col gap-6">
      <nav aria-label="Dashboard" className="flex items-center gap-3">
        <NavLink to="/dashboard" end className={LINK_CLASS}>
          Products
        </NavLink>
        {session && hasRole(session.user) && (
          <NavLink to="/dashboard/upload" className={LINK_CLASS}>
            Upload
          </NavLink>
        )}
        {session && isAdmin(session.user) && (
          <>
            <NavLink to="/dashboard/waitlist" className={LINK_CLASS}>
              Waitlist
            </NavLink>
            <NavLink to="/dashboard/analytics" className={LINK_CLASS}>
              Analytics
            </NavLink>
          </>
        )}
        <button
          type="button"
          onClick={() => {
            signOut.mutate()
          }}
          className="ml-auto rounded-chip border border-line px-3 py-1 text-sm text-muted"
        >
          Sign out
        </button>
      </nav>
      {signOut.isError && (
        <p role="alert" className="text-danger">
          Could not sign out: {signOut.error.message}
        </p>
      )}
      <Outlet />
    </div>
  )
}
