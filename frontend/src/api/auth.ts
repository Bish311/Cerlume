import { useMutation, useQueryClient } from '@tanstack/react-query'
import type { Session } from '@supabase/supabase-js'
import { useEffect, useState } from 'react'
import { ConfigError } from '../lib/errors'
import { getSupabase } from '../lib/supabase'
import { ApiError } from './client'

const UNAUTHORIZED = 401

interface SessionState {
  session: Session | null
  loading: boolean
}

interface Credentials {
  email: string
  password: string
}

export function useSession(): SessionState {
  const [state, setState] = useState<SessionState>({ session: null, loading: true })
  useEffect(() => {
    const { data } = getSupabase().auth.onAuthStateChange((_event, session) => {
      setState({ session, loading: false })
    })
    return () => {
      data.subscription.unsubscribe()
    }
  }, [])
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

export function useSignIn() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ email, password }: Credentials) => {
      const { error } = await getSupabase().auth.signInWithPassword({ email, password })
      if (error) {
        throw error
      }
    },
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
