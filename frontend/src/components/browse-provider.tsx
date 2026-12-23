import { useEffect, useEffectEvent, useRef, type ReactNode } from 'react'
import { useLocation } from 'react-router'
import { useSession } from '../api/auth'
import { BrowseContext } from '../lib/browse-context'
import { isSignInRequired, SEARCH_SIGN_IN_TEXT } from '../lib/quota'
import { LOGIN_PATH } from '../lib/redirect'
import { useBrowseSearch } from '../lib/use-browse-search'
import { SignInPrompt } from './sign-in-prompt'

export function BrowseProvider({ children }: { children: ReactNode }) {
  const browse = useBrowseSearch()
  const { session, loading } = useSession()
  const location = useLocation()
  const userId = session?.user.id
  const knownUser = useRef<string>(undefined)
  const clearSearch = useEffectEvent(browse.reset)
  const closePrompt = useEffectEvent(browse.closeSignIn)
  const dropRejected = useEffectEvent(() => {
    if (isSignInRequired(browse.search.error)) {
      browse.search.reset()
    }
  })

  useEffect(() => {
    if (loading) {
      return
    }
    if (knownUser.current && knownUser.current !== userId) {
      clearSearch()
    } else if (userId) {
      dropRejected()
    }
    knownUser.current = userId
  }, [loading, userId])

  useEffect(() => {
    closePrompt()
  }, [location.key])

  return (
    <BrowseContext value={browse}>
      {browse.signInNeeded && location.pathname !== LOGIN_PATH && (
        <SignInPrompt message={SEARCH_SIGN_IN_TEXT} onClose={browse.closeSignIn} />
      )}
      {children}
    </BrowseContext>
  )
}
