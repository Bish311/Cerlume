import type { ChatTurn } from '../api/types'
import { splitAnswer } from '../lib/chat-text'
import { InlineProduct } from './inline-product'

export function ChatMessage({ role, content }: ChatTurn) {
  if (role === 'user') {
    return <p className="self-end rounded-card bg-raised px-4 py-2 wrap-anywhere">{content}</p>
  }
  return (
    <div className="flex flex-col self-start whitespace-pre-wrap wrap-anywhere">
      {splitAnswer(content).map((part, index) =>
        part.kind === 'product' ? (
          <InlineProduct key={`${String(index)}-${part.id}`} id={part.id} />
        ) : (
          <span key={String(index)}>{part.text}</span>
        ),
      )}
    </div>
  )
}
