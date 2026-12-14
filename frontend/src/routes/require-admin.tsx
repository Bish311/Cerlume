import { Navigate, Outlet } from 'react-router'
import { useSession } from '../api/auth'
import { isAdmin } from '../lib/ownership'

export function RequireAdmin() {
  const { session, loading } = useSession()
  if (loading) {
    return <p role="status" className="py-12 text-center text-muted">Loading...</p>
  }
  if (!session || !isAdmin(session.user)) {
    return <Navigate to="/dashboard" replace />
  }
  return <Outlet />
}
