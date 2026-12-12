import { Navigate, Outlet, useLocation } from 'react-router'
import { useSession } from '../api/auth'
import { loginPath } from '../lib/redirect'

export function RequireAuth() {
  const { session, loading } = useSession()
  const location = useLocation()
  if (loading) {
    return <p role="status" className="py-12 text-center text-muted">Loading...</p>
  }
  if (!session) {
    return <Navigate to={loginPath(location.pathname, location.search)} replace />
  }
  return <Outlet />
}
