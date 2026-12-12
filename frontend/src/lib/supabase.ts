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
