import { useEffect, useRef } from 'react'
import { Link, useLocation } from 'react-router'
import { loginPath } from '../lib/redirect'

interface SignInPromptProps {
  message: string
  onClose: () => void
}

export function SignInPrompt({ message, onClose }: SignInPromptProps) {
  const location = useLocation()
  const dialog = useRef<HTMLDivElement>(null)
  const signIn = useRef<HTMLAnchorElement>(null)
  const dismiss = useRef<HTMLButtonElement>(null)
  const close = useRef(onClose)

  useEffect(() => {
    close.current = onClose
  })

  useEffect(() => {
    const opener = document.activeElement
    signIn.current?.focus()
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        close.current()
        return
      }
      const first = signIn.current
      const last = dismiss.current
      if (event.key !== 'Tab' || !first || !last) {
        return
      }
      const outside = !dialog.current?.contains(document.activeElement)
      if (outside || (event.shiftKey && document.activeElement === first)) {
        event.preventDefault()
        const target = event.shiftKey ? last : first
        target.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      }
    }
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('keydown', onKeyDown)
      if (opener instanceof HTMLElement && opener.isConnected) {
        opener.focus()
      }
    }
  }, [])

  return (
    <div
      ref={dialog}
      role="dialog"
      aria-modal="true"
      aria-labelledby="sign-in-prompt-title"
      className="fixed inset-0 z-10 flex items-center justify-center bg-bg/80 p-gutter"
    >
      <div className="flex w-full max-w-sm flex-col gap-4 rounded-card border border-line bg-surface p-6">
        <h2 id="sign-in-prompt-title" className="font-bold tracking-tight text-2xl">
          {message}
        </h2>
        <div className="flex gap-3">
          <Link
            ref={signIn}
            to={loginPath(location.pathname, location.search)}
            className="rounded-card bg-accent px-5 py-2 font-semibold text-accent-ink"
          >
            Sign in
          </Link>
          <button
            ref={dismiss}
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
