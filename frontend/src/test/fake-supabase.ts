const SIGNED_OUT = { error: null }

type AuthListener = (event: string, session: unknown) => void

export function fakeSupabase(session: unknown, signOut: () => Promise<unknown> = () => Promise.resolve(SIGNED_OUT)) {
  const listeners = new Set<AuthListener>()
  let current = session
  return {
    emit: (event: string, next: unknown) => {
      current = next
      for (const listener of listeners) {
        listener(event, next)
      }
    },
    auth: {
      getSession: () => Promise.resolve({ data: { session: current } }),
      signOut,
      onAuthStateChange: (listener: AuthListener) => {
        listeners.add(listener)
        listener('INITIAL_SESSION', current)
        return { data: { subscription: { unsubscribe: () => listeners.delete(listener) } } }
      },
    },
  }
}

export const liveSupabase = { current: fakeSupabase(null) }

export const ADMIN_SESSION = {
  access_token: 'jwt-admin',
  user: { id: 'admin-id', app_metadata: { role: 'admin' } },
}

export const DEMO_SESSION = {
  access_token: 'jwt-demo',
  user: { id: 'demo-id', app_metadata: { role: 'demo' } },
}

export const WAITLISTED_SESSION = {
  access_token: 'jwt-waitlisted',
  user: { id: 'waitlisted-id', app_metadata: {} },
}
