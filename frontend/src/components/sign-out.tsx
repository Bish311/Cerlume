import type { useSignOut } from '../api/auth'
import { buttonClass } from '../lib/ui-classes'

type SignOut = ReturnType<typeof useSignOut>

export function SignOutButton({ signOut, className }: { signOut: SignOut; className: string }) {
  return (
    <button
      type="button"
      onClick={() => {
        signOut.mutate()
      }}
      className={`${className} max-sm:min-h-11 ${buttonClass('secondary', 'sm')}`}
    >
      Sign out
    </button>
  )
}

export function SignOutError({ signOut }: { signOut: SignOut }) {
  if (!signOut.isError) {
    return null
  }
  return (
    <p role="alert" className="text-danger">
      Could not sign out: {signOut.error.message}
    </p>
  )
}
