import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ADMIN_SESSION, DEMO_SESSION, WAITLISTED_SESSION, fakeSupabase } from '../test/fake-supabase'
import { WaitlistBanner } from './waitlist-banner'

let session: unknown = null

vi.mock('../lib/supabase', () => ({ getSupabase: () => fakeSupabase(session) }))

afterEach(cleanup)

describe('WaitlistBanner', () => {
  it('tells a signed-in user with no role that they are on the waitlist', () => {
    session = WAITLISTED_SESSION
    render(<WaitlistBanner />)
    expect(screen.getByRole('status').textContent).toBe("You're on the waitlist. We'll let you in soon.")
  })

  it('is hidden for demo and admin users and when signed out', () => {
    for (const current of [DEMO_SESSION, ADMIN_SESSION, null]) {
      session = current
      const { unmount } = render(<WaitlistBanner />)
      expect(screen.queryByRole('status')).toBeNull()
      unmount()
    }
  })
})
