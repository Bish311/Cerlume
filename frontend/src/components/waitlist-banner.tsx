import { useSession } from '../api/auth'
import { hasRole } from '../lib/ownership'

export function WaitlistBanner() {
  const { session } = useSession()
  if (!session || hasRole(session.user)) {
    return null
  }
  return (
    <p role="status" className="border-b border-line bg-raised p-gutter text-center text-sm">
      You&apos;re on the waitlist. We&apos;ll let you in soon.
    </p>
  )
}
