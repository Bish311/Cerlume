import { Link, useLocation } from 'react-router'
import { loginPath } from '../lib/redirect'

interface SignInPromptProps {
  message: string
  onClose: () => void
}

export function SignInPrompt({ message, onClose }: SignInPromptProps) {
  const location = useLocation()
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="sign-in-prompt-title"
      onKeyDown={(event) => {
        if (event.key === 'Escape') {
          onClose()
        }
      }}
      className="fixed inset-0 z-10 flex items-center justify-center bg-bg/80 p-gutter"
    >
      <div className="flex w-full max-w-sm flex-col gap-4 rounded-card border border-line bg-surface p-6">
        <h2 id="sign-in-prompt-title" className="font-display text-2xl">
          {message}
        </h2>
        <div className="flex gap-3">
          <Link
            to={loginPath(location.pathname, location.search)}
            autoFocus
            className="rounded-card bg-accent px-5 py-2 font-semibold text-accent-ink"
          >
            Sign in
          </Link>
          <button
            type="button"
            onClick={onClose}
            className="rounded-card border border-line px-5 py-2 text-muted"
          >
            Not now
          </button>
        </div>
      </div>
    </div>
  )
}
