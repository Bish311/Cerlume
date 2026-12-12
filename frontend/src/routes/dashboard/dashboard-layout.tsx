import { NavLink, Outlet } from 'react-router'
import { useSignOut } from '../../api/auth'

const LINK_CLASS = ({ isActive }: { isActive: boolean }) =>
  `rounded-chip border px-3 py-1 text-sm ${isActive ? 'border-accent text-accent' : 'border-line text-muted'}`

export function DashboardLayout() {
  const signOut = useSignOut()
  return (
    <div className="flex flex-col gap-6">
      <nav aria-label="Dashboard" className="flex items-center gap-3">
        <NavLink to="/dashboard" end className={LINK_CLASS}>
          Products
        </NavLink>
        <NavLink to="/dashboard/upload" className={LINK_CLASS}>
          Upload
        </NavLink>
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
      <Outlet />
    </div>
  )
}
