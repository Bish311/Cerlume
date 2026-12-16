import { useLocation, useNavigate } from 'react-router'
import { useSignOut } from '../api/auth'
import { ApiError } from '../api/client'
import { loginPath } from './redirect'

const UNAUTHORIZED = 401

export function useUnauthorizedRedirect(): (error: Error) => void {
  const navigate = useNavigate()
  const location = useLocation()
  const signOut = useSignOut()
  return (error) => {
    if (error instanceof ApiError && error.status === UNAUTHORIZED) {
      signOut.mutate(undefined, {
        onSettled: () => {
          void navigate(loginPath(location.pathname, location.search), { replace: true })
        },
      })
    }
  }
}
