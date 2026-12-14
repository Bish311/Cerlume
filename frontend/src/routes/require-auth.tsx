import { Navigate, Outlet, useLocation } from 'react-router'
import { useSession } from '../api/auth'
import { LoadingStatus } from '../components/loading-status'
import { loginPath } from '../lib/redirect'
import { hasRole } from '../lib/ownership'
import { useRoleRefresh } from '../lib/use-role-refresh'

export function RequireAuth() {
  const { session, loading } = useSession()
  const role = useRoleRefresh(session)
  const location = useLocation()
  if (loading || role.refreshing) {
    return <LoadingStatus />
  }
  if (!role.session) {
    return <Navigate to={loginPath(location.pathname, location.search)} replace />
  }
  if (role.failed) {
    return (
      <div role="alert" className="flex flex-col items-center gap-3 py-12 text-danger">
        <p>Couldn&apos;t check your access.</p>
        <button
          type="button"
          onClick={role.retry}
          className="rounded-chip border border-line px-3 py-1 text-sm text-muted"
        >
          Retry
        </button>
      </div>
    )
  }
  return hasRole(role.session.user) ? <Outlet /> : null
}
