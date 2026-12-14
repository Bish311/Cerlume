import { Navigate, Outlet } from 'react-router'
import { useSession } from '../api/auth'
import { LoadingStatus } from '../components/loading-status'
import { isAdmin } from '../lib/ownership'

export function RequireAdmin() {
  const { session, loading } = useSession()
  if (loading) {
    return <LoadingStatus />
  }
  if (!session || !isAdmin(session.user)) {
    return <Navigate to="/dashboard" replace />
  }
  return <Outlet />
}
