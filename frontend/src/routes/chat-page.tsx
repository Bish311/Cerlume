import { useState, type SyntheticEvent } from 'react'
import { StepList, type StepLine } from '../components/progress-steps'
import { ChatMessage } from '../components/chat-message'
import { SignInPrompt } from '../components/sign-in-prompt'
import { statusText } from '../lib/chat-text'
import { CHAT_SIGN_IN_TEXT } from '../lib/quota'
import { useChat } from '../lib/use-chat'

const MAX_MESSAGE_CHARS = 1000

export function ChatPage() {
  const chat = useChat()
  const [text, setText] = useState('')

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    const message = text.trim()
    if (message) {
      chat.send(message)
      setText('')
    }
  }

  const lines: StepLine[] = []
  for (const [index, status] of chat.statuses.entries()) {
    lines.push({ id: String(index), text: statusText(status), done: true })
  }

  return (
    <div className="mx-auto flex w-full max-w-2xl flex-col gap-4">
      {chat.signInNeeded && <SignInPrompt message={CHAT_SIGN_IN_TEXT} onClose={chat.closeSignIn} />}
      <h1 className="font-bold tracking-tight text-3xl">Ask about the catalogue</h1>
      <div role="log" aria-live="polite" className="flex flex-col gap-3">
        {chat.turns.map((turn, index) => (
          <ChatMessage key={String(index)} role={turn.role} content={turn.content} />
        ))}
      </div>
      {lines.length > 0 && <StepList lines={lines} label="Assistant steps" />}
      <p role="status" className="text-muted">
        {chat.pending ? 'Thinking...' : ''}
      </p>
      {chat.error && (
        <p role="alert" className="text-danger">
          {chat.error}
        </p>
      )}
      <form onSubmit={submit} className="flex gap-2">
        <label className="flex-1">
          <span className="sr-only">Message</span>
          <input
            type="text"
            value={text}
            maxLength={MAX_MESSAGE_CHARS}
            placeholder="Ask for a lamp, a comparison, a price"
            onChange={(event) => {
              setText(event.target.value)
            }}
            className="w-full rounded-card border border-line bg-surface px-4 py-2 text-fg placeholder:text-muted"
          />
        </label>
        <button
          type="submit"
          disabled={chat.pending}
          className="rounded-card bg-accent px-5 py-2 font-semibold text-accent-ink disabled:opacity-60"
        >
          Send
        </button>
      </form>
    </div>
  )
}
