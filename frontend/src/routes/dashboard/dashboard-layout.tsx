import { NavLink, Outlet } from 'react-router'
import { useSession, useSignOut } from '../../api/auth'
import { hasRole, isAdmin } from '../../lib/ownership'
import { buttonClass } from '../../lib/ui-classes'

const LINK_BASE = 'inline-flex min-h-11 items-center'
const ACTIVE_LINK = 'text-fg font-semibold underline decoration-accent decoration-2 underline-offset-8'

const LINK_CLASS = ({ isActive }: { isActive: boolean }) => `${LINK_BASE} ${isActive ? ACTIVE_LINK : 'text-muted'}`

export function DashboardLayout() {
  const signOut = useSignOut()
  const { session } = useSession()
  return (
    <div className="flex flex-col gap-6">
      <nav aria-label="Dashboard" className="flex flex-wrap items-center gap-x-5 gap-y-2">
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
          className={`ml-auto max-sm:min-h-11 ${buttonClass('secondary', 'sm')}`}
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
