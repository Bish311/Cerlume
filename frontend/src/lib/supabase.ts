import { createClient, type SupabaseClient } from '@supabase/supabase-js'
import { ConfigError } from './errors'

let client: SupabaseClient | undefined

export function getSupabase(): SupabaseClient {
  if (client) {
    return client
  }
  const url = import.meta.env.VITE_SUPABASE_URL
  const anonKey = import.meta.env.VITE_SUPABASE_ANON_KEY
  if (!url || !anonKey) {
    throw new ConfigError('VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY must be set')
  }
  client = createClient(url, anonKey)
  return client
}

const WRONG_CODE = 'That code is wrong or expired.'
const OTP_REJECTED = 'otp_expired'

function isOtpRejected(error: unknown): boolean {
  return typeof error === 'object' && error !== null && 'code' in error && error.code === OTP_REJECTED
}

export async function sendCode(email: string): Promise<void> {
  const { error } = await getSupabase().auth.signInWithOtp({
    email,
    options: { shouldCreateUser: true },
  })
  if (error) {
    throw error
  }
}

export async function verifyCode(email: string, token: string): Promise<void> {
  const { error } = await getSupabase().auth.verifyOtp({ email, token, type: 'email' })
  if (isOtpRejected(error)) {
    throw new Error(WRONG_CODE)
  }
  if (error) {
    throw error
  }
}
