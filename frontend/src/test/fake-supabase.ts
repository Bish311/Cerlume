export function fakeSupabase(session: unknown) {
  return {
    auth: {
      getSession: () => Promise.resolve({ data: { session } }),
      signOut: () => Promise.resolve({ error: null }),
      onAuthStateChange: (callback: (event: string, session: unknown) => void) => {
        callback('INITIAL_SESSION', session)
        return { data: { subscription: { unsubscribe: () => undefined } } }
      },
    },
  }
}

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
