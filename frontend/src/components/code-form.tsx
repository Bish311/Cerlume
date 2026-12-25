import { useState, type SyntheticEvent } from 'react'
import { useVerifyCode } from '../api/auth'
import { buttonClass } from '../lib/ui-classes'
import { TextField } from './text-field'

interface CodeFormProps {
  email: string
  onVerified: () => void
  onBack: () => void
}

export function CodeForm({ email, onVerified, onBack }: CodeFormProps) {
  const [code, setCode] = useState('')
  const verify = useVerifyCode()

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    verify.mutate({ email, code }, { onSuccess: onVerified })
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <p className="text-muted">We sent a 6-digit code to {email}.</p>
      <TextField
        label="6-digit code"
        required
        inputMode="numeric"
        autoComplete="one-time-code"
        autoFocus
        maxLength={6}
        pattern="[0-9]{6}"
        className="text-2xl tracking-widest"
        value={code}
        onChange={(event) => {
          setCode(event.target.value)
        }}
      />
      {verify.isError && (
        <p role="alert" className="text-danger">
          {verify.error.message}
        </p>
      )}
      <button
        type="submit"
        disabled={verify.isPending}
        className={buttonClass('primary')}
      >
        Sign in
      </button>
      <button type="button" onClick={onBack} className={`-ml-3 self-start ${buttonClass('quiet', 'sm')}`}>
        Use a different email
      </button>
    </form>
  )
}
