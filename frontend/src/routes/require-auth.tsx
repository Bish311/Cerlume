import { Navigate, Outlet, useLocation } from 'react-router'
import { useSession } from '../api/auth'
import { WaitlistBanner } from '../components/waitlist-banner'
import { loginPath } from '../lib/redirect'
import { hasRole } from '../lib/ownership'
import { useRoleRefresh } from '../lib/use-role-refresh'

function Loading() {
  return <p role="status" className="py-12 text-center text-muted">Loading...</p>
}

export function RequireAuth() {
  const { session, loading } = useSession()
  const role = useRoleRefresh(session)
  const location = useLocation()
  if (loading || role.refreshing) {
    return <Loading />
  }
  if (!role.session) {
    return <Navigate to={loginPath(location.pathname, location.search)} replace />
  }
  if (!hasRole(role.session.user)) {
    return <WaitlistBanner />
  }
  return <Outlet />
}
