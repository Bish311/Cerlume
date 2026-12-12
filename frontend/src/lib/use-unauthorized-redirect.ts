import { useLocation, useNavigate } from 'react-router'
import { ApiError } from '../api/client'
import { loginPath } from './redirect'

const UNAUTHORIZED = 401

export function useUnauthorizedRedirect(): (error: Error) => void {
  const navigate = useNavigate()
  const location = useLocation()
  return (error) => {
    if (error instanceof ApiError && error.status === UNAUTHORIZED) {
      void navigate(loginPath(location.pathname, location.search), { replace: true })
    }
  }
}
