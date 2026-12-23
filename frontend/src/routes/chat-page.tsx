import { useEffect, useRef, useState, type SyntheticEvent } from 'react'
import { StepList, type StepLine } from '../components/progress-steps'
import { ChatExamples } from '../components/chat-examples'
import { ChatMessage } from '../components/chat-message'
import { PageTitle } from '../components/page-title'
import { SignInPrompt } from '../components/sign-in-prompt'
import { statusText } from '../lib/chat-text'
import { CHAT_SIGN_IN_TEXT } from '../lib/quota'
import { buttonClass } from '../lib/ui-classes'
import { useChat } from '../lib/use-chat'

const MAX_MESSAGE_CHARS = 1000

export function ChatPage() {
  const chat = useChat()
  const [text, setText] = useState('')
  const input = useRef<HTMLInputElement>(null)
  const page = useRef<HTMLDivElement>(null)
  const justSent = useRef(false)

  useEffect(() => {
    if (justSent.current) {
      justSent.current = false
      page.current?.scrollIntoView({ block: 'end' })
    }
  }, [chat.turns])

  function pick(example: string) {
    setText(example)
    input.current?.focus()
  }

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    const message = text.trim()
    if (message) {
      justSent.current = true
      chat.send(message)
      setText('')
      input.current?.focus({ preventScroll: true })
    }
  }

  const lines: StepLine[] = []
  for (const [index, status] of chat.statuses.entries()) {
    lines.push({ id: String(index), text: statusText(status), done: true })
  }

  return (
    <div ref={page} className="mx-auto flex w-full max-w-2xl scroll-mb-32 flex-col gap-4">
      <PageTitle name="Chat" />
      {chat.signInNeeded && <SignInPrompt message={CHAT_SIGN_IN_TEXT} onClose={chat.closeSignIn} />}
      <h1 className="font-bold tracking-tight text-3xl">Ask about the catalogue</h1>
      {chat.turns.length === 0 && <ChatExamples onPick={pick} />}
      <div role="log" aria-live="polite" className="flex flex-col gap-3 **:focus-visible:scroll-mb-20">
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
      <form onSubmit={submit} className="sticky bottom-0 bg-bg py-2 unstuck:static">
        <div className="flex items-center gap-1 rounded-card border border-line bg-surface p-1">
          <label className="min-w-0 flex-1">
            <span className="sr-only">Message</span>
            <input
              ref={input}
              type="text"
              value={text}
              maxLength={MAX_MESSAGE_CHARS}
              placeholder="Ask for a lamp, a comparison, a price"
              onChange={(event) => {
                setText(event.target.value)
              }}
              className="min-h-11 w-full rounded-control bg-transparent px-3 text-fg placeholder:text-muted"
            />
          </label>
          <button type="submit" disabled={chat.pending} className={buttonClass('primary')}>
            Send
          </button>
        </div>
      </form>
    </div>
  )
}
