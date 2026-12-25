import { useState, type SyntheticEvent } from 'react'
import { useSendCode } from '../api/auth'
import { buttonClass } from '../lib/ui-classes'
import { TextField } from './text-field'

interface EmailFormProps {
  autoFocus: boolean
  onSent: (email: string) => void
}

export function EmailForm({ autoFocus, onSent }: EmailFormProps) {
  const [email, setEmail] = useState('')
  const sendCode = useSendCode()

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    sendCode.mutate(email, {
      onSuccess: () => {
        onSent(email)
      },
    })
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <p className="text-muted">We email you a 6-digit code. No password needed.</p>
      <TextField
        label="Email"
        type="email"
        required
        autoComplete="email"
        autoFocus={autoFocus}
        value={email}
        onChange={(event) => {
          setEmail(event.target.value)
        }}
      />
      {sendCode.isError && (
        <p role="alert" className="text-danger">
          {sendCode.error.message}
        </p>
      )}
      <button
        type="submit"
        disabled={sendCode.isPending}
        className={buttonClass('primary')}
      >
        Email me a code
      </button>
    </form>
  )
}
