import type { Session } from '@supabase/supabase-js'
import { useEffect, useRef, useState } from 'react'
import { getSupabase } from './supabase'
import { hasRole } from './ownership'

interface RoleRefresh {
  session: Session | null
  refreshing: boolean
}

export function useRoleRefresh(session: Session | null): RoleRefresh {
  const [refreshed, setRefreshed] = useState<Session | null>(null)
  const [settled, setSettled] = useState(false)
  const started = useRef(false)
  const current = refreshed ?? session
  const waitlisted = current !== null && !hasRole(current.user)

  useEffect(() => {
    if (!waitlisted || started.current) {
      return
    }
    started.current = true
    getSupabase()
      .auth.refreshSession()
      .then(
        ({ data }) => {
          setRefreshed(data.session)
          setSettled(true)
        },
        () => {
          setSettled(true)
        },
      )
  }, [waitlisted])

  return { session: current, refreshing: waitlisted && !settled }
}
