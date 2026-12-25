import { useSignOut } from '../api/auth'
import { PageTitle } from '../components/page-title'
import { SignOutButton, SignOutError } from '../components/sign-out'

export function WaitlistedAccount({ email }: { email: string | undefined }) {
  const signOut = useSignOut()
  return (
    <div className="flex flex-col items-start gap-6">
      <PageTitle name="Account" />
      <h1 className="font-bold tracking-tight text-3xl">Account</h1>
      {email && <p className="wrap-anywhere">Signed in as {email}</p>}
      <SignOutButton signOut={signOut} className="" />
      <SignOutError signOut={signOut} />
    </div>
  )
}
