import { useEffect, useRef } from 'react'
import { NavigationType, useLocation, useNavigationType } from 'react-router'

export const FROM_HEADER_SEARCH = 'from-header-search'

export function useFocusOnNavigate() {
  const content = useRef<HTMLElement>(null)
  const location = useLocation()
  const state: unknown = location.state
  const type = useNavigationType()
  const view = `${location.pathname} ${new URLSearchParams(location.search).get('page') ?? ''}`
  const keep = type === NavigationType.Push && state === FROM_HEADER_SEARCH
  const shown = useRef(view)

  useEffect(() => {
    if (shown.current === view) {
      return
    }
    shown.current = view
    if (!keep && !content.current?.contains(document.activeElement)) {
      content.current?.focus({ preventScroll: true })
    }
  }, [view, keep])

  return content
}
