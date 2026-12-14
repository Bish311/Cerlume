import { useState, type SyntheticEvent } from 'react'
import { useSendCode } from '../api/auth'
import { TextField } from './text-field'

interface EmailFormProps {
  onSent: (email: string) => void
}

export function EmailForm({ onSent }: EmailFormProps) {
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
      <TextField
        label="Email"
        type="email"
        required
        autoComplete="email"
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
        className="rounded-card bg-accent px-5 py-2 font-semibold text-accent-ink disabled:opacity-60"
      >
        Email me a code
      </button>
    </form>
  )
}
