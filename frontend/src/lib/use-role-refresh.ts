import type { Session } from '@supabase/supabase-js'
import { useEffect, useRef, useState } from 'react'
import { getSupabase } from './supabase'
import { hasRole } from './ownership'
import { withTimeout } from './with-timeout'

const SESSION_REFRESH_TIMEOUT_MS = 10_000

type Phase = 'pending' | 'settled' | 'failed'

interface RoleRefresh {
  session: Session | null
  refreshing: boolean
  failed: boolean
  retry: () => void
}

export function useRoleRefresh(session: Session | null): RoleRefresh {
  const [refreshed, setRefreshed] = useState<Session | null>(null)
  const [phase, setPhase] = useState<Phase>('pending')
  const [attempt, setAttempt] = useState(0)
  const ran = useRef(-1)
  const current = session && refreshed?.user.id === session.user.id ? refreshed : session
  const waitlisted = current !== null && !hasRole(current.user)

  useEffect(() => {
    if (!waitlisted || ran.current === attempt) {
      return
    }
    ran.current = attempt
    withTimeout(getSupabase().auth.refreshSession(), SESSION_REFRESH_TIMEOUT_MS).then(
      ({ data, error }) => {
        setRefreshed(data.session)
        setPhase(error ? 'failed' : 'settled')
      },
      () => {
        setPhase('failed')
      },
    )
  }, [waitlisted, attempt])

  function retry() {
    setPhase('pending')
    setAttempt((count) => count + 1)
  }

  return {
    session: current,
    refreshing: waitlisted && phase === 'pending',
    failed: waitlisted && phase === 'failed',
    retry,
  }
}
