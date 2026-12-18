import { useMutation, useQueryClient } from '@tanstack/react-query'
import type { Session } from '@supabase/supabase-js'
import { useEffect, useState } from 'react'
import { clearSaved } from '../lib/browse-storage'
import { ConfigError } from '../lib/errors'
import { getSupabase, sendCode, verifyCode } from '../lib/supabase'
import { ApiError } from './client'

const UNAUTHORIZED = 401

interface SessionState {
  session: Session | null
  loading: boolean
}

interface CodeEntry {
  email: string
  code: string
}

function watchSession(onChange: (state: SessionState) => void): () => void {
  try {
    const { data } = getSupabase().auth.onAuthStateChange((_event, session) => {
      onChange({ session, loading: false })
    })
    return () => {
      data.subscription.unsubscribe()
    }
  } catch (error) {
    if (error instanceof ConfigError) {
      onChange({ session: null, loading: false })
      return () => undefined
    }
    throw error
  }
}

export function useSession(): SessionState {
  const [state, setState] = useState<SessionState>({ session: null, loading: true })
  useEffect(() => watchSession(setState), [])
  return state
}

export async function accessToken(): Promise<string | null> {
  const { data } = await getSupabase().auth.getSession()
  return data.session?.access_token ?? null
}

export async function optionalToken(): Promise<string | undefined> {
  try {
    return (await accessToken()) ?? undefined
  } catch (error) {
    if (error instanceof ConfigError) {
      return undefined
    }
    throw error
  }
}

export function useSendCode() {
  return useMutation({ mutationFn: sendCode })
}

export function useVerifyCode() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ email, code }: CodeEntry) => verifyCode(email, code),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['product'] })
      void queryClient.invalidateQueries({ queryKey: ['products'] })
    },
  })
}

export function useSignOut() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async () => {
      const { error } = await getSupabase().auth.signOut()
      if (error) {
        throw error
      }
    },
    onSuccess: () => {
      queryClient.clear()
      clearSaved()
    },
  })
}

export async function requireToken(): Promise<string> {
  const token = await accessToken()
  if (!token) {
    throw new ApiError(UNAUTHORIZED, 'unauthorized', 'Sign in to continue', '')
  }
  return token
}
