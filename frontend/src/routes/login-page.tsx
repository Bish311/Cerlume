import { useState, type SyntheticEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { useSignIn } from '../api/auth'
import { safeNext } from '../lib/redirect'

const FIELD_CLASS = 'w-full rounded-card border border-line bg-surface px-4 py-2 text-fg'

export function LoginPage() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const signIn = useSignIn()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const demoEmail = import.meta.env.VITE_DEMO_EMAIL
  const demoPassword = import.meta.env.VITE_DEMO_PASSWORD

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    signIn.mutate(
      { email, password },
      {
        onSuccess: () => {
          void navigate(safeNext(params.get('next')), { replace: true })
        },
      },
    )
  }

  return (
    <div className="mx-auto flex max-w-sm flex-col gap-6">
      <h1 className="font-display text-3xl">Merchant sign in</h1>
      <form onSubmit={submit} className="flex flex-col gap-4">
        <label className="flex flex-col gap-1">
          <span>Email</span>
          <input
            type="email"
            required
            autoComplete="username"
            value={email}
            onChange={(event) => {
              setEmail(event.target.value)
            }}
            className={FIELD_CLASS}
          />
        </label>
        <label className="flex flex-col gap-1">
          <span>Password</span>
          <input
            type="password"
            required
            autoComplete="current-password"
            value={password}
            onChange={(event) => {
              setPassword(event.target.value)
            }}
            className={FIELD_CLASS}
          />
        </label>
        {signIn.isError && (
          <p role="alert" className="text-danger">
            {signIn.error.message}
          </p>
        )}
        <button
          type="submit"
          disabled={signIn.isPending}
          className="rounded-card bg-accent px-5 py-2 font-semibold text-accent-ink disabled:opacity-60"
        >
          Sign in
        </button>
      </form>
      {demoEmail && demoPassword && (
        <section className="rounded-card border border-line bg-surface p-4 text-sm">
          <h2 className="font-semibold">Demo account</h2>
          <p className="text-muted">
            Email: <code className="text-fg">{demoEmail}</code>
          </p>
          <p className="text-muted">
            Password: <code className="text-fg">{demoPassword}</code>
          </p>
        </section>
      )}
    </div>
  )
}
