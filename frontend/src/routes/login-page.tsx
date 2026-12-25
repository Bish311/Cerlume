import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { CodeForm } from '../components/code-form'
import { EmailForm } from '../components/email-form'
import { PageTitle } from '../components/page-title'
import { safeNext } from '../lib/redirect'

export function LoginPage() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const [email, setEmail] = useState<string | null>(null)
  const [changing, setChanging] = useState(false)

  return (
    <div className="mx-auto flex max-w-sm flex-col gap-6">
      <PageTitle name="Sign in" />
      <h1 className="font-bold tracking-tight text-3xl">Sign in</h1>
      {email === null ? (
        <EmailForm autoFocus={changing} onSent={setEmail} />
      ) : (
        <CodeForm
          email={email}
          onVerified={() => {
            void navigate(safeNext(params.get('next')), { replace: true })
          }}
          onBack={() => {
            setChanging(true)
            setEmail(null)
          }}
        />
      )}
    </div>
  )
}
