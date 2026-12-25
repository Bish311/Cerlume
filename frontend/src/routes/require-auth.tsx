import { Navigate, Outlet, useLocation } from 'react-router'
import { useSession } from '../api/auth'
import { LoadingStatus } from '../components/loading-status'
import { loginPath } from '../lib/redirect'
import { hasRole } from '../lib/ownership'
import { buttonClass } from '../lib/ui-classes'
import { useRoleRefresh } from '../lib/use-role-refresh'
import { WaitlistedAccount } from './waitlisted-account'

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
      <div role="alert" className="flex flex-col items-start gap-3 py-12">
        <p className="text-xl font-bold text-danger">Couldn&apos;t check your access.</p>
        <button
          type="button"
          onClick={role.retry}
          className={buttonClass('secondary', 'sm')}
        >
          Retry
        </button>
      </div>
    )
  }
  return hasRole(role.session.user) ? <Outlet /> : <WaitlistedAccount email={role.session.user.email} />
}
